/** PC Control — quick launch, pending approvals, PC activity, safety. */
import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AppWindow,
  Calculator,
  FileText,
  FolderOpen,
  GitBranch,
  Globe,
  Music2,
  Play,
  ShieldCheck,
  SquareTerminal,
} from 'lucide-react'
import { toast } from 'sonner'
import { api } from '../lib/api'
import { staxxyWS } from '../lib/ws'
import type { Activity, Settings } from '../lib/types'
import { usePcStore } from '../stores/pc'

const QUICK_APPS = [
  { label: 'Notepad', target: 'notepad', icon: FileText },
  { label: 'Explorer', target: 'explorer', icon: FolderOpen },
  { label: 'Calculator', target: 'calc', icon: Calculator },
  { label: 'Browser', target: 'msedge', icon: Globe },
  { label: 'Terminal', target: 'wt', icon: SquareTerminal },
  { label: 'Spotify', target: 'spotify', icon: Music2 },
]

const QUICK_SITES = [
  { label: 'GitHub', target: 'github.com', icon: GitBranch },
  { label: 'YouTube', target: 'youtube.com', icon: Play },
]

export function PcControlPage() {
  const queryClient = useQueryClient()
  const pending = usePcStore((s) => s.pending)
  const remove = usePcStore((s) => s.remove)
  const [busy, setBusy] = useState<string | null>(null)

  const { data: activity } = useQuery({
    queryKey: ['pc-activity'],
    queryFn: () => api.get<Activity[]>('/api/pc/activity?limit=30'),
  })
  const { data: settings } = useQuery({
    queryKey: ['settings'],
    queryFn: () => api.get<Settings>('/api/settings'),
  })

  const launch = async (kind: 'app' | 'website', target: string, label: string) => {
    setBusy(target)
    try {
      const res = await api.post<{ ok: boolean; error?: string; next_step?: string }>(
        '/api/pc/open',
        { kind, target },
      )
      if (res.ok) {
        toast.success(`Opened ${label}`)
      } else {
        toast.error(`Couldn't open ${label}`, { description: res.error })
      }
      queryClient.invalidateQueries({ queryKey: ['pc-activity'] })
    } catch (e) {
      toast.error(`Couldn't open ${label}`, { description: String(e) })
    } finally {
      setBusy(null)
    }
  }

  const decide = (id: string, approved: boolean) => {
    staxxyWS.send({ type: 'tool_decision', id, approved })
    remove(id)
  }

  const setConfirmRisky = async (value: boolean) => {
    await api.patch('/api/settings', { values: { pc_confirm_risky: String(value) } })
    queryClient.invalidateQueries({ queryKey: ['settings'] })
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5 p-6">
      {/* Quick launch */}
      <section className="glass space-y-3 p-5">
        <h3 className="text-sm font-semibold uppercase tracking-widest text-ink-300">
          Quick launch
        </h3>
        <div className="grid grid-cols-4 gap-2">
          {QUICK_APPS.map(({ label, target, icon: Icon }) => (
            <button
              key={target}
              onClick={() => void launch('app', target, label)}
              disabled={busy === target}
              className="flex flex-col items-center gap-2 rounded-xl border border-neon-500/15 bg-void-800/50 py-3 text-xs text-ink-300 transition hover:border-neon-500/40 hover:bg-void-700/60 hover:text-neon-300 disabled:opacity-40"
            >
              <Icon size={18} />
              {label}
            </button>
          ))}
          {QUICK_SITES.map(({ label, target, icon: Icon }) => (
            <button
              key={target}
              onClick={() => void launch('website', target, label)}
              disabled={busy === target}
              className="flex flex-col items-center gap-2 rounded-xl border border-neon-500/15 bg-void-800/50 py-3 text-xs text-ink-300 transition hover:border-neon-500/40 hover:bg-void-700/60 hover:text-neon-300 disabled:opacity-40"
            >
              <Icon size={18} />
              {label}
            </button>
          ))}
        </div>
        <p className="text-xs text-ink-500">
          Or just ask Staxxy in chat — “open spotify”, “run a command”, “what's running?”
        </p>
      </section>

      {/* Pending approvals */}
      <section className="glass space-y-3 p-5">
        <h3 className="text-sm font-semibold uppercase tracking-widest text-ink-300">
          Pending approvals
        </h3>
        {pending.length === 0 ? (
          <p className="text-sm text-ink-500">
            Nothing waiting. When Staxxy needs permission, it shows up here (and as a popup
            anywhere in the app).
          </p>
        ) : (
          pending.map((p) => (
            <div
              key={p.id}
              className="space-y-2 rounded-xl border border-neon-500/25 bg-void-800/60 p-3"
            >
              <p className="text-sm">{p.summary}</p>
              <div className="flex justify-end gap-2">
                <button
                  onClick={() => decide(p.id, false)}
                  className="rounded-lg px-3 py-1.5 text-xs text-ink-300 transition hover:bg-void-700"
                >
                  Deny
                </button>
                <button
                  onClick={() => decide(p.id, true)}
                  className="rounded-lg bg-neon-600 px-3 py-1.5 text-xs text-white transition hover:bg-neon-500"
                >
                  Approve
                </button>
              </div>
            </div>
          ))
        )}
      </section>

      {/* PC activity */}
      <section className="glass space-y-3 p-5">
        <h3 className="text-sm font-semibold uppercase tracking-widest text-ink-300">
          PC activity
        </h3>
        {(activity ?? []).length === 0 ? (
          <p className="text-sm text-ink-500">No PC actions yet.</p>
        ) : (
          <ul className="space-y-1.5">
            {(activity ?? []).map((a) => (
              <li key={a.id} className="flex items-center gap-2 text-sm">
                <AppWindow size={13} className="shrink-0 text-neon-400" />
                <span className="min-w-0 flex-1 truncate text-ink-100">{a.summary}</span>
                <span className="shrink-0 font-mono text-[10px] text-ink-500">
                  {a.created_at.slice(11, 16)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* Safety */}
      <section className="glass space-y-3 p-5">
        <h3 className="flex items-center gap-2 text-sm font-semibold uppercase tracking-widest text-ink-300">
          <ShieldCheck size={15} className="text-neon-400" /> Safety
        </h3>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={(settings?.pc_confirm_risky ?? 'true') === 'true'}
            onChange={(e) => void setConfirmRisky(e.target.checked)}
            className="accent-neon-500"
          />
          Ask before risky actions (closing apps)
        </label>
        <p className="text-xs text-ink-500">
          Terminal commands <span className="text-ink-300">always</span> require confirmation —
          that can't be turned off. Every PC action is recorded in the activity log.
        </p>
      </section>
    </div>
  )
}
