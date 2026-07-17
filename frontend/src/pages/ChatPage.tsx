import { useEffect, useRef, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Mic, MicOff, Plus, Send, Trash2, Volume2, VolumeX } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import { toast } from 'sonner'
import { api } from '../lib/api'
import { staxxyWS } from '../lib/ws'
import type { ChatMessage, Conversation } from '../lib/types'
import { speak, stopSpeaking } from '../lib/audio/tts'
import { startMicMeter, stopMicMeter } from '../lib/audio/mic'
import { sttSupported, startStt, type SttSession } from '../lib/speech/stt'
import { useAgentStore } from '../stores/agent'

interface LiveMessage {
  role: 'user' | 'assistant'
  content: string
  streaming?: boolean
}

export function ChatPage() {
  const queryClient = useQueryClient()
  const [activeId, setActiveId] = useState<number | null>(null)
  const [live, setLive] = useState<LiveMessage[]>([])
  const [input, setInput] = useState('')
  const [listening, setListening] = useState(false)
  const sttRef = useRef<SttSession | null>(null)
  const bottomRef = useRef<HTMLDivElement>(null)
  const agentState = useAgentStore((s) => s.state)
  const setAgentState = useAgentStore((s) => s.setState)

  const { data: conversations } = useQuery({
    queryKey: ['conversations'],
    queryFn: () => api.get<Conversation[]>('/api/conversations'),
  })

  const { data: history } = useQuery({
    queryKey: ['messages', activeId],
    queryFn: () => api.get<ChatMessage[]>(`/api/conversations/${activeId}/messages`),
    enabled: activeId !== null,
  })

  // Reset live buffer when switching conversations
  useEffect(() => setLive([]), [activeId])

  // WS streaming wiring
  useEffect(() => {
    const offToken = staxxyWS.on('chat_token', (d) => {
      if (d.conversation_id !== activeId) return
      setLive((prev) => {
        const last = prev[prev.length - 1]
        if (last?.role === 'assistant' && last.streaming) {
          return [...prev.slice(0, -1), { ...last, content: last.content + d.token }]
        }
        return [...prev, { role: 'assistant', content: d.token, streaming: true }]
      })
    })
    const offDone = staxxyWS.on('chat_done', (d) => {
      if (d.conversation_id !== activeId) return
      setLive((prev) => {
        const last = prev[prev.length - 1]
        if (last?.role === 'assistant' && last.streaming) {
          return [...prev.slice(0, -1), { role: 'assistant', content: d.content }]
        }
        return [...prev, { role: 'assistant', content: d.content }]
      })
      queryClient.invalidateQueries({ queryKey: ['conversations'] })
      if (d.auto_speak && useAgentStore.getState().state !== 'sleeping') {
        speak(d.content).catch(() =>
          toast.error('Voice failed', { description: 'Could not synthesize speech.' }),
        )
      }
    })
    const offConv = staxxyWS.on('conversation_updated', () => {
      queryClient.invalidateQueries({ queryKey: ['conversations'] })
    })
    return () => {
      offToken()
      offDone()
      offConv()
    }
  }, [activeId, queryClient])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [live, history])

  const newConversation = async () => {
    const conv = await api.post<Conversation>('/api/conversations')
    await queryClient.invalidateQueries({ queryKey: ['conversations'] })
    setActiveId(conv.id)
  }

  const deleteConversation = async (id: number) => {
    await api.delete(`/api/conversations/${id}`)
    if (activeId === id) setActiveId(null)
    queryClient.invalidateQueries({ queryKey: ['conversations'] })
  }

  const send = async (textOverride?: string) => {
    const text = (textOverride ?? input).trim()
    if (!text) return
    stopSpeaking()
    let convId = activeId
    if (convId === null) {
      const conv = await api.post<Conversation>('/api/conversations')
      convId = conv.id
      setActiveId(convId)
      queryClient.invalidateQueries({ queryKey: ['conversations'] })
    }
    setLive((prev) => [...prev, { role: 'user', content: text }])
    setInput('')
    staxxyWS.send({ type: 'chat', conversation_id: convId, text })
  }

  const toggleMic = async () => {
    if (listening) {
      sttRef.current?.stop()
      return
    }
    if (!sttSupported()) {
      toast.error('Speech input unavailable', {
        description: 'This browser has no speech recognition. Use Edge or Chrome, or type instead.',
      })
      return
    }
    stopSpeaking()
    setListening(true)
    setAgentState('listening')
    void startMicMeter()
    sttRef.current = startStt(
      (interim) => setInput(interim),
      (final) => {
        setListening(false)
        stopMicMeter()
        setAgentState('idle')
        sttRef.current = null
        if (final) void send(final)
      },
      (message) => toast.error('Speech input', { description: message }),
    )
    if (!sttRef.current) {
      setListening(false)
      stopMicMeter()
      setAgentState('idle')
    }
  }

  // merge saved history with the live buffer (avoid duplicates once refetched)
  const historyMessages: LiveMessage[] = (history ?? []).map((m) => ({
    role: m.role,
    content: m.content,
  }))
  const messages = [...historyMessages, ...live.slice(liveOverlap(historyMessages, live))]

  return (
    <div className="flex h-full">
      {/* Conversations sidebar */}
      <div className="flex w-60 shrink-0 flex-col border-r border-neon-500/10 bg-void-900/30">
        <div className="p-3">
          <button
            onClick={newConversation}
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-neon-500/30 bg-neon-600/15 py-2 text-sm text-neon-300 transition hover:bg-neon-600/25 neon-glow"
          >
            <Plus size={15} /> New chat
          </button>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
          {(conversations ?? []).map((c) => (
            <div
              key={c.id}
              onClick={() => setActiveId(c.id)}
              className={`group mb-1 flex cursor-pointer items-center gap-2 rounded-lg px-3 py-2 text-sm transition ${
                activeId === c.id
                  ? 'bg-neon-600/20 text-ink-100'
                  : 'text-ink-300 hover:bg-void-700/60'
              }`}
            >
              <span className="min-w-0 flex-1 truncate">{c.title}</span>
              <button
                onClick={(e) => {
                  e.stopPropagation()
                  void deleteConversation(c.id)
                }}
                className="hidden shrink-0 text-ink-500 hover:text-red-400 group-hover:block"
              >
                <Trash2 size={13} />
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Chat area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="min-h-0 flex-1 space-y-4 overflow-y-auto p-6">
          {messages.length === 0 && (
            <div className="flex h-full flex-col items-center justify-center gap-3 text-center">
              <div className="text-2xl font-semibold neon-text">Hey Spydeyy 👋</div>
              <p className="max-w-sm text-sm text-ink-500">
                Talk to me about anything — your day, your projects, or ask me to manage tasks,
                notes and memories for you.
              </p>
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div
                className={`max-w-[75%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${
                  m.role === 'user'
                    ? 'bg-neon-600/25 border border-neon-500/25'
                    : 'glass'
                }`}
              >
                <div className="prose prose-invert prose-sm max-w-none [&_p]:my-1 [&_pre]:my-2 [&_pre]:rounded-lg [&_pre]:bg-void-950/80 [&_pre]:p-3 [&_code]:font-mono [&_code]:text-neon-300 [&_ul]:my-1 [&_ol]:my-1">
                  <ReactMarkdown>{m.content}</ReactMarkdown>
                </div>
                {m.role === 'assistant' && !m.streaming && (
                  <button
                    onClick={() => void speak(m.content)}
                    className="mt-1 text-ink-500 transition hover:text-neon-300"
                    title="Speak this"
                  >
                    <Volume2 size={13} />
                  </button>
                )}
              </div>
            </div>
          ))}
          {agentState === 'thinking' && (
            <div className="flex items-center gap-2 text-xs text-ink-500">
              <span className="inline-block h-1.5 w-1.5 animate-pulse rounded-full bg-neon-400" />
              Staxxy is thinking…
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Composer */}
        <div className="border-t border-neon-500/10 p-4">
          <div className="glass-strong flex items-end gap-2 p-2">
            <button
              onClick={toggleMic}
              className={`shrink-0 rounded-xl p-2.5 transition ${
                listening
                  ? 'bg-neon-500 text-void-950 neon-glow'
                  : 'text-ink-300 hover:bg-void-700 hover:text-neon-300'
              }`}
              title={listening ? 'Stop listening' : 'Speak to Staxxy'}
            >
              {listening ? <MicOff size={18} /> : <Mic size={18} />}
            </button>
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault()
                  void send()
                }
              }}
              placeholder={listening ? 'Listening…' : 'Message Staxxy…'}
              rows={1}
              className="max-h-36 min-h-[2.5rem] flex-1 resize-none bg-transparent px-2 py-2 text-sm outline-none placeholder:text-ink-500"
            />
            <button
              onClick={() => stopSpeaking()}
              className="shrink-0 rounded-xl p-2.5 text-ink-300 transition hover:bg-void-700 hover:text-neon-300"
              title="Stop speaking"
            >
              <VolumeX size={18} />
            </button>
            <button
              onClick={() => void send()}
              disabled={!input.trim()}
              className="shrink-0 rounded-xl bg-neon-600 p-2.5 text-white transition hover:bg-neon-500 disabled:opacity-30 neon-glow"
            >
              <Send size={18} />
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

/** How many live messages are already present at the end of history. */
function liveOverlap(history: LiveMessage[], live: LiveMessage[]): number {
  let overlap = 0
  for (let take = live.length; take > 0; take--) {
    const tail = history.slice(-take)
    if (tail.length < take) continue
    const match = tail.every(
      (h, i) => h.role === live[i].role && h.content === live[i].content,
    )
    if (match) {
      overlap = take
      break
    }
  }
  return overlap
}
