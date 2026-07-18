import { useEffect } from 'react'
import { HashRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Toaster, toast } from 'sonner'
import { Sidebar } from './components/layout/Sidebar'
import { Topbar } from './components/layout/Topbar'
import { ConfirmGateModal } from './components/ConfirmGateModal'
import { staxxyWS } from './lib/ws'
import { API_BASE, isTauri, showNativeWindow } from './lib/env'
import { useAgentStore } from './stores/agent'
import { usePcStore } from './stores/pc'
import type { PendingConfirm } from './lib/types'
import { DashboardPage } from './pages/DashboardPage'
import { ChatPage } from './pages/ChatPage'
import { VoicePage } from './pages/VoicePage'
import { NotesPage } from './pages/NotesPage'
import { TasksPage } from './pages/TasksPage'
import { MemoryPage } from './pages/MemoryPage'
import { SettingsPage } from './pages/SettingsPage'
import { PcControlPage } from './pages/PcControlPage'
import { ComingSoonPage } from './pages/ComingSoonPage'

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, staleTime: 5_000 } },
})

/** Conversations started by the wake word — their replies are always spoken. */
const wakeConversations = new Set<number>()

function GlobalWiring() {
  const setState = useAgentStore((s) => s.setState)
  useEffect(() => {
    staxxyWS.connect()
    const offState = staxxyWS.on('agent_state', (d) => {
      const current = useAgentStore.getState().state
      // Sleeping is user-chosen; speaking is frontend-owned (TTS playback
      // ends it). Everything else — including wake-word listening — is
      // driven by the backend, so let its transitions through.
      if (current === 'sleeping') return
      if (d.state === 'idle' && current === 'speaking') return
      setState(d.state)
    })
    const offWake = staxxyWS.on('wake_word', () => {
      if (isTauri) void showNativeWindow()
      toast('Staxxy is listening…', { description: 'Heard the wake word.' })
    })
    // Bare "hey staxxy": raise the window and speak the greeting; while it
    // plays the backend's ears are suspended (notifySpeaking), then they
    // listen for the follow-up command — no clicks needed.
    const offGreeting = staxxyWS.on('wake_greeting', (d: { text: string }) => {
      if (isTauri) void showNativeWindow()
      void import('./lib/audio/tts').then(({ speak }) =>
        speak(d.text).catch(() => undefined),
      )
    })
    const offWakeChat = staxxyWS.on(
      'wake_chat',
      (d: { conversation_id: number; text: string }) => {
        if (isTauri) void showNativeWindow()
        wakeConversations.add(d.conversation_id)
        toast('You said', { description: d.text })
        queryClient.invalidateQueries({ queryKey: ['conversations'] })
      },
    )
    const offDone = staxxyWS.on(
      'chat_done',
      (d: { conversation_id: number; content: string }) => {
        if (!wakeConversations.has(d.conversation_id)) return
        wakeConversations.delete(d.conversation_id)
        void import('./lib/audio/tts').then(({ speak }) =>
          speak(d.content).catch(() => undefined),
        )
      },
    )
    // "Stop, Staxxy" heard while she talks → cut the voice instantly.
    const offStop = staxxyWS.on('stop_speaking', () => {
      void import('./lib/audio/tts').then(({ stopSpeaking }) => stopSpeaking())
      toast('Okay, stopping.')
    })
    const offMem = staxxyWS.on('memories_saved', (mems: { content: string }[]) => {
      queryClient.invalidateQueries({ queryKey: ['memories'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard'] })
      for (const m of mems.slice(0, 3)) {
        toast('Staxxy remembered', { description: m.content })
      }
    })
    const offTool = staxxyWS.on('tool_call', (d: { name: string }) => {
      queryClient.invalidateQueries({ queryKey: ['tasks'] })
      queryClient.invalidateQueries({ queryKey: ['notes'] })
      queryClient.invalidateQueries({ queryKey: ['memories'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard'] })
      queryClient.invalidateQueries({ queryKey: ['pc-activity'] })
      toast(`Staxxy used ${d.name.replaceAll('_', ' ')}`)
    })
    const offConfirm = staxxyWS.on(
      'tool_confirm',
      (d: Omit<PendingConfirm, 'received_at'>) => {
        usePcStore.getState().add({ ...d, received_at: Date.now() })
        toast('Staxxy is asking permission', { description: d.summary, duration: 8000 })
      },
    )
    const offResolved = staxxyWS.on('tool_confirm_resolved', (d: { id: string }) => {
      usePcStore.getState().remove(d.id)
      queryClient.invalidateQueries({ queryKey: ['pc-activity'] })
    })
    return () => {
      offState()
      offWake()
      offGreeting()
      offWakeChat()
      offDone()
      offStop()
      offMem()
      offTool()
      offConfirm()
      offResolved()
    }
  }, [setState])

  // Restore the chosen output speaker once per launch.
  useEffect(() => {
    void (async () => {
      try {
        const settings = await fetch(`${API_BASE}/api/settings`).then((r) => r.json())
        if (settings.output_device) {
          const { setOutputDevice } = await import('./lib/audio/tts')
          setOutputDevice(settings.output_device)
        }
      } catch {
        /* backend not up yet — Settings page applies it on change anyway */
      }
    })()
  }, [])

  // Break reminders — polls settings; timer runs client-side.
  useEffect(() => {
    let timer: ReturnType<typeof setInterval> | undefined
    let lastBreak = Date.now()
    const check = async () => {
      try {
        const settings = await fetch(`${API_BASE}/api/settings`).then((r) => r.json())
        const enabled = settings.break_reminders === 'true'
        const intervalMs = Number(settings.break_interval_min || 50) * 60_000
        if (enabled && Date.now() - lastBreak >= intervalMs) {
          lastBreak = Date.now()
          toast('Break time 🌿', {
            description: "You've been at it a while, Spydeyy — stretch those legs.",
            duration: 15_000,
          })
          if (settings.auto_speak === 'true' && useAgentStore.getState().state === 'idle') {
            const { speak } = await import('./lib/audio/tts')
            void speak('Hey Spydeyy, you have been at it a while. Time for a quick break.').catch(
              () => undefined,
            )
          }
        }
      } catch {
        /* backend momentarily down — skip */
      }
    }
    timer = setInterval(check, 60_000)
    return () => clearInterval(timer)
  }, [])
  return null
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <HashRouter>
        <GlobalWiring />
        <ConfirmGateModal />
        <div className="flex h-full">
          <Sidebar />
          <div className="flex min-w-0 flex-1 flex-col">
            <Topbar />
            <main className="min-h-0 flex-1 overflow-y-auto">
              <Routes>
                <Route path="/" element={<DashboardPage />} />
                <Route path="/chat" element={<ChatPage />} />
                <Route path="/voice" element={<VoicePage />} />
                <Route path="/notes" element={<NotesPage />} />
                <Route path="/tasks" element={<TasksPage />} />
                <Route path="/memory" element={<MemoryPage />} />
                <Route path="/pc-control" element={<PcControlPage />} />
                <Route path="/settings" element={<SettingsPage />} />
                <Route path="*" element={<ComingSoonPage />} />
              </Routes>
            </main>
          </div>
        </div>
        <Toaster
          theme="dark"
          position="bottom-right"
          toastOptions={{
            style: {
              background: 'rgba(16,16,24,0.9)',
              border: '1px solid rgba(168,85,247,0.25)',
              color: '#f2f0fa',
              backdropFilter: 'blur(16px)',
            },
          }}
        />
      </HashRouter>
    </QueryClientProvider>
  )
}
