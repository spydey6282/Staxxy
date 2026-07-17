import { useRef, useState } from 'react'
import { Mic, Square } from 'lucide-react'
import { toast } from 'sonner'
import { StaxxyHexagon } from '../components/hexagon/StaxxyHexagon'
import { useAgentStore } from '../stores/agent'
import { api } from '../lib/api'
import { staxxyWS } from '../lib/ws'
import { speak, stopSpeaking } from '../lib/audio/tts'
import { startMicMeter, stopMicMeter } from '../lib/audio/mic'
import { sttSupported, startStt, type SttSession } from '../lib/speech/stt'
import type { Conversation } from '../lib/types'
import { useEffect } from 'react'

export function VoicePage() {
  const state = useAgentStore((s) => s.state)
  const setState = useAgentStore((s) => s.setState)
  const [transcript, setTranscript] = useState('')
  const [reply, setReply] = useState('')
  const [convId, setConvId] = useState<number | null>(null)
  const sttRef = useRef<SttSession | null>(null)
  const convRef = useRef<number | null>(null)

  useEffect(() => {
    const offToken = staxxyWS.on('chat_token', (d) => {
      if (d.conversation_id !== convRef.current) return
      setReply((r) => r + d.token)
    })
    const offDone = staxxyWS.on('chat_done', (d) => {
      if (d.conversation_id !== convRef.current) return
      setReply(d.content)
      speak(d.content).catch(() =>
        toast.error('Voice failed', { description: 'Could not synthesize speech.' }),
      )
    })
    return () => {
      offToken()
      offDone()
    }
  }, [])

  const startTalk = async () => {
    if (!sttSupported()) {
      toast.error('Speech input unavailable', {
        description:
          'This browser has no speech recognition — use Edge or Chrome, or the Chat page to type.',
      })
      return
    }
    stopSpeaking()
    setTranscript('')
    setReply('')
    setState('listening')
    void startMicMeter()
    sttRef.current = startStt(
      (interim) => setTranscript(interim),
      async (final) => {
        stopMicMeter()
        sttRef.current = null
        if (!final) {
          setState('idle')
          return
        }
        setTranscript(final)
        setState('thinking')
        let id = convId ?? convRef.current
        if (id === null) {
          const conv = await api.post<Conversation>('/api/conversations')
          id = conv.id
          setConvId(id)
        }
        convRef.current = id
        staxxyWS.send({ type: 'chat', conversation_id: id, text: final })
      },
      (message) => {
        toast.error('Speech input', { description: message })
        setState('idle')
      },
    )
    if (!sttRef.current) setState('idle')
  }

  const stopAll = () => {
    sttRef.current?.stop()
    stopMicMeter()
    stopSpeaking()
    setState('idle')
  }

  const busy = state === 'listening' || state === 'thinking' || state === 'speaking'

  return (
    <div className="flex h-full flex-col items-center justify-center gap-8 p-8">
      <StaxxyHexagon size={280} />

      <div className="flex min-h-24 w-full max-w-xl flex-col items-center gap-3 text-center">
        {transcript && (
          <div className="glass w-full px-4 py-2.5 text-sm text-ink-300">
            <span className="mr-2 text-[10px] uppercase tracking-widest text-ink-500">You</span>
            {transcript}
          </div>
        )}
        {reply && (
          <div className="glass-strong w-full px-4 py-2.5 text-sm">
            <span className="mr-2 text-[10px] uppercase tracking-widest text-neon-400">
              Staxxy
            </span>
            {reply}
          </div>
        )}
        {!transcript && !reply && (
          <p className="text-sm text-ink-500">
            {sttSupported()
              ? 'Tap the mic and start talking to Staxxy.'
              : 'Speech recognition unavailable in this browser — try Edge or Chrome.'}
          </p>
        )}
      </div>

      <div className="flex items-center gap-4">
        {busy ? (
          <button
            onClick={stopAll}
            className="flex h-16 w-16 items-center justify-center rounded-full border border-red-500/40 bg-red-500/15 text-red-300 transition hover:bg-red-500/25"
            title="Stop"
          >
            <Square size={22} />
          </button>
        ) : (
          <button
            onClick={() => void startTalk()}
            className="flex h-16 w-16 items-center justify-center rounded-full bg-neon-600 text-white transition hover:bg-neon-500 neon-glow"
            title="Talk to Staxxy"
          >
            <Mic size={24} />
          </button>
        )}
      </div>
      <div className="text-xs capitalize tracking-[0.25em] text-ink-500">{state}</div>
    </div>
  )
}
