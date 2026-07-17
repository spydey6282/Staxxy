import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Sparkles, CheckCircle2, Circle, ArrowRight, Volume2 } from 'lucide-react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import type { DashboardData } from '../lib/types'
import { StaxxyHexagon } from '../components/hexagon/StaxxyHexagon'
import { speak } from '../lib/audio/tts'
import { toast } from 'sonner'
import ReactMarkdown from 'react-markdown'

const GREETING: Record<string, string> = {
  morning: 'Good morning',
  afternoon: 'Good afternoon',
  evening: 'Good evening',
  night: 'Up late',
}

export function DashboardPage() {
  const queryClient = useQueryClient()
  const [briefing, setBriefing] = useState<string | null>(null)
  const [briefingLoading, setBriefingLoading] = useState(false)

  const { data } = useQuery({
    queryKey: ['dashboard'],
    queryFn: () => api.get<DashboardData>('/api/dashboard'),
    refetchInterval: 30_000,
  })

  const runBriefing = async () => {
    setBriefingLoading(true)
    try {
      const res = await api.post<{ ok: boolean; briefing?: string; error?: string }>(
        '/api/dashboard/briefing',
      )
      if (res.ok && res.briefing) {
        setBriefing(res.briefing)
        void speak(res.briefing).catch(() => undefined)
      } else {
        setBriefing(res.error ?? 'Briefing failed for an unknown reason.')
      }
    } catch (e) {
      toast.error('Briefing failed', { description: String(e) })
    } finally {
      setBriefingLoading(false)
    }
  }

  const toggleTask = async (id: number) => {
    await api.patch(`/api/tasks/${id}`, { status: 'done' })
    queryClient.invalidateQueries({ queryKey: ['dashboard'] })
    queryClient.invalidateQueries({ queryKey: ['tasks'] })
  }

  if (!data) {
    return <div className="p-8 text-sm text-ink-500">Loading…</div>
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6 p-6">
      {/* Hero */}
      <div className="glass flex items-center gap-6 p-6">
        <StaxxyHexagon size={130} />
        <div className="min-w-0 flex-1">
          <h2 className="text-2xl font-bold">
            {GREETING[data.day_part]}, <span className="neon-text">{data.user_name}</span>
          </h2>
          <p className="mt-1 text-sm text-ink-500">{data.date}</p>
          <div className="mt-3 flex flex-wrap gap-4 text-xs text-ink-300">
            <span>
              <b className="text-neon-300">{data.counts.open_tasks}</b> open tasks
            </span>
            <span>
              <b className="text-neon-300">{data.counts.notes}</b> notes
            </span>
            <span>
              <b className="text-neon-300">{data.counts.memories}</b> memories
            </span>
            <span>
              <b className="text-neon-300">{data.counts.conversations}</b> conversations
            </span>
          </div>
        </div>
        <button
          onClick={() => void runBriefing()}
          disabled={briefingLoading}
          className="flex shrink-0 items-center gap-2 rounded-xl border border-neon-500/30 bg-neon-600/15 px-4 py-2.5 text-sm text-neon-300 transition hover:bg-neon-600/25 disabled:opacity-50 neon-glow"
        >
          <Sparkles size={15} />
          {briefingLoading ? 'Composing…' : 'Briefing'}
        </button>
      </div>

      {briefing && (
        <div className="glass-strong flex items-start gap-3 p-5">
          <Volume2 size={16} className="mt-0.5 shrink-0 text-neon-400" />
          <div className="prose prose-invert prose-sm max-w-none text-sm leading-relaxed [&_p]:my-1">
            <ReactMarkdown>{briefing}</ReactMarkdown>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Tasks */}
        <section className="glass p-5">
          <header className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold uppercase tracking-widest text-ink-300">
              Today's tasks
            </h3>
            <Link to="/tasks" className="flex items-center gap-1 text-xs text-neon-400 hover:underline">
              All tasks <ArrowRight size={12} />
            </Link>
          </header>
          {data.tasks.length === 0 ? (
            <p className="text-sm text-ink-500">Nothing on the list. Enjoy the calm ✨</p>
          ) : (
            <ul className="space-y-2">
              {data.tasks.map((t) => (
                <li key={t.id} className="flex items-center gap-2.5 text-sm">
                  <button
                    onClick={() => void toggleTask(t.id)}
                    className="text-ink-500 transition hover:text-neon-400"
                  >
                    <Circle size={15} />
                  </button>
                  <span className="min-w-0 flex-1 truncate">{t.title}</span>
                  {t.due && <span className="shrink-0 text-xs text-ink-500">{t.due}</span>}
                  <span
                    className={`h-1.5 w-1.5 shrink-0 rounded-full ${
                      t.priority === 'high'
                        ? 'bg-red-400'
                        : t.priority === 'medium'
                          ? 'bg-amber-400'
                          : 'bg-emerald-400'
                    }`}
                  />
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* Notes */}
        <section className="glass p-5">
          <header className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold uppercase tracking-widest text-ink-300">
              Recent notes
            </h3>
            <Link to="/notes" className="flex items-center gap-1 text-xs text-neon-400 hover:underline">
              All notes <ArrowRight size={12} />
            </Link>
          </header>
          {data.notes.length === 0 ? (
            <p className="text-sm text-ink-500">No notes yet — tell me something to remember.</p>
          ) : (
            <ul className="space-y-2">
              {data.notes.map((n) => (
                <li key={n.id} className="truncate text-sm text-ink-100">
                  {n.title}
                  <span className="ml-2 text-xs text-ink-500">
                    {n.updated_at.slice(0, 10)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      {/* Activity */}
      <section className="glass p-5">
        <h3 className="mb-3 text-sm font-semibold uppercase tracking-widest text-ink-300">
          Activity
        </h3>
        {data.activity.length === 0 ? (
          <p className="text-sm text-ink-500">Quiet so far. Everything I do shows up here.</p>
        ) : (
          <ul className="space-y-1.5">
            {data.activity.map((a) => (
              <li key={a.id} className="flex items-center gap-2.5 text-sm">
                <CheckCircle2 size={13} className="shrink-0 text-neon-500" />
                <span className="min-w-0 flex-1 truncate text-ink-300">{a.summary}</span>
                <span className="shrink-0 font-mono text-[10px] text-ink-500">
                  {a.created_at.slice(11, 16)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
