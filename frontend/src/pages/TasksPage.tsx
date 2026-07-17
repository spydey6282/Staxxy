import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, Circle, Plus, Trash2 } from 'lucide-react'
import { api } from '../lib/api'
import type { Task } from '../lib/types'

export function TasksPage() {
  const queryClient = useQueryClient()
  const [title, setTitle] = useState('')
  const [due, setDue] = useState('')
  const [priority, setPriority] = useState<'low' | 'medium' | 'high'>('medium')
  const [filter, setFilter] = useState<'open' | 'done' | 'all'>('open')

  const { data: tasks } = useQuery({
    queryKey: ['tasks', filter],
    queryFn: () => api.get<Task[]>(`/api/tasks?status=${filter}`),
  })

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['tasks'] })
    queryClient.invalidateQueries({ queryKey: ['dashboard'] })
  }

  const addTask = async () => {
    if (!title.trim()) return
    await api.post('/api/tasks', { title: title.trim(), due: due || null, priority })
    setTitle('')
    setDue('')
    refresh()
  }

  const toggle = async (t: Task) => {
    await api.patch(`/api/tasks/${t.id}`, { status: t.status === 'open' ? 'done' : 'open' })
    refresh()
  }

  const remove = async (id: number) => {
    await api.delete(`/api/tasks/${id}`)
    refresh()
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5 p-6">
      {/* Composer */}
      <div className="glass flex flex-wrap items-center gap-2 p-3">
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && void addTask()}
          placeholder="Add a task…"
          className="min-w-40 flex-1 rounded-lg bg-void-800/80 px-3 py-2 text-sm outline-none placeholder:text-ink-500 focus:ring-1 focus:ring-neon-500/50"
        />
        <input
          type="date"
          value={due}
          onChange={(e) => setDue(e.target.value)}
          className="rounded-lg bg-void-800/80 px-3 py-2 text-sm text-ink-300 outline-none [color-scheme:dark]"
        />
        <select
          value={priority}
          onChange={(e) => setPriority(e.target.value as typeof priority)}
          className="rounded-lg bg-void-800/80 px-3 py-2 text-sm text-ink-300 outline-none"
        >
          <option value="low">Low</option>
          <option value="medium">Medium</option>
          <option value="high">High</option>
        </select>
        <button
          onClick={() => void addTask()}
          disabled={!title.trim()}
          className="flex items-center gap-1.5 rounded-lg bg-neon-600 px-3.5 py-2 text-sm text-white transition hover:bg-neon-500 disabled:opacity-30"
        >
          <Plus size={15} /> Add
        </button>
      </div>

      {/* Filter */}
      <div className="flex gap-2">
        {(['open', 'done', 'all'] as const).map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`rounded-full px-3.5 py-1 text-xs capitalize transition ${
              filter === f
                ? 'bg-neon-600/25 text-neon-300 border border-neon-500/30'
                : 'border border-transparent text-ink-500 hover:text-ink-300'
            }`}
          >
            {f}
          </button>
        ))}
      </div>

      {/* List */}
      <ul className="space-y-2">
        {(tasks ?? []).map((t) => (
          <li key={t.id} className="glass group flex items-center gap-3 px-4 py-3">
            <button
              onClick={() => void toggle(t)}
              className="shrink-0 text-ink-500 transition hover:text-neon-400"
            >
              {t.status === 'done' ? (
                <CheckCircle2 size={18} className="text-neon-500" />
              ) : (
                <Circle size={18} />
              )}
            </button>
            <div className="min-w-0 flex-1">
              <div
                className={`truncate text-sm ${
                  t.status === 'done' ? 'text-ink-500 line-through' : ''
                }`}
              >
                {t.title}
              </div>
              {t.notes && <div className="truncate text-xs text-ink-500">{t.notes}</div>}
            </div>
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
            <button
              onClick={() => void remove(t.id)}
              className="hidden shrink-0 text-ink-500 hover:text-red-400 group-hover:block"
            >
              <Trash2 size={15} />
            </button>
          </li>
        ))}
        {(tasks ?? []).length === 0 && (
          <p className="pt-6 text-center text-sm text-ink-500">
            No {filter !== 'all' ? filter : ''} tasks. Ask Staxxy to add one, or use the box above.
          </p>
        )}
      </ul>
    </div>
  )
}
