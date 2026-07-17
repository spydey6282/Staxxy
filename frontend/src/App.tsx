import { useEffect } from 'react'
import { HashRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Toaster, toast } from 'sonner'
import { Sidebar } from './components/layout/Sidebar'
import { Topbar } from './components/layout/Topbar'
import { staxxyWS } from './lib/ws'
import { useAgentStore } from './stores/agent'
import { DashboardPage } from './pages/DashboardPage'
import { ChatPage } from './pages/ChatPage'
import { VoicePage } from './pages/VoicePage'
import { NotesPage } from './pages/NotesPage'
import { TasksPage } from './pages/TasksPage'
import { MemoryPage } from './pages/MemoryPage'
import { SettingsPage } from './pages/SettingsPage'
import { ComingSoonPage } from './pages/ComingSoonPage'

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, staleTime: 5_000 } },
})

function GlobalWiring() {
  const setState = useAgentStore((s) => s.setState)
  useEffect(() => {
    staxxyWS.connect()
    const offState = staxxyWS.on('agent_state', (d) => {
      const current = useAgentStore.getState().state
      // Backend can't force us out of sleeping/speaking/listening mid-activity
      if (current === 'sleeping') return
      if (d.state === 'idle' && (current === 'speaking' || current === 'listening')) return
      setState(d.state)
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
      toast(`Staxxy used ${d.name.replaceAll('_', ' ')}`)
    })
    return () => {
      offState()
      offMem()
      offTool()
    }
  }, [setState])

  // Break reminders — polls settings; timer runs client-side.
  useEffect(() => {
    let timer: ReturnType<typeof setInterval> | undefined
    let lastBreak = Date.now()
    const check = async () => {
      try {
        const settings = await fetch('/api/settings').then((r) => r.json())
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
