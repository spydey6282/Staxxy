import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil, Pin, Plus, Search, Trash2, X } from 'lucide-react'
import { api } from '../lib/api'
import type { Memory, MemoryCategory } from '../lib/types'

const CATEGORIES: (MemoryCategory | 'all')[] = [
  'all',
  'identity',
  'preference',
  'project',
  'goal',
  'habit',
  'fact',
  'correction',
]

const CATEGORY_COLORS: Record<string, string> = {
  identity: 'bg-sky-500/20 text-sky-300 border-sky-500/30',
  preference: 'bg-pink-500/20 text-pink-300 border-pink-500/30',
  project: 'bg-neon-500/20 text-neon-300 border-neon-500/30',
  goal: 'bg-amber-500/20 text-amber-300 border-amber-500/30',
  habit: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30',
  fact: 'bg-void-600 text-ink-300 border-void-600',
  correction: 'bg-red-500/20 text-red-300 border-red-500/30',
}

export function MemoryPage() {
  const queryClient = useQueryClient()
  const [category, setCategory] = useState<(typeof CATEGORIES)[number]>('all')
  const [query, setQuery] = useState('')
  const [editingId, setEditingId] = useState<number | null>(null)
  const [draft, setDraft] = useState('')
  const [adding, setAdding] = useState(false)
  const [newContent, setNewContent] = useState('')
  const [newCategory, setNewCategory] = useState<MemoryCategory>('fact')

  const { data: memories } = useQuery({
    queryKey: ['memories', category],
    queryFn: () =>
      api.get<Memory[]>(
        category === 'all' ? '/api/memories' : `/api/memories?category=${category}`,
      ),
  })

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['memories'] })
    queryClient.invalidateQueries({ queryKey: ['dashboard'] })
  }

  const filtered = (memories ?? []).filter((m) =>
    query ? m.content.toLowerCase().includes(query.toLowerCase()) : true,
  )

  const saveEdit = async (id: number) => {
    await api.patch(`/api/memories/${id}`, { content: draft })
    setEditingId(null)
    refresh()
  }

  const forget = async (id: number) => {
    await api.delete(`/api/memories/${id}`)
    refresh()
  }

  const togglePin = async (m: Memory) => {
    await api.patch(`/api/memories/${m.id}`, { pinned: !m.pinned })
    refresh()
  }

  const addMemory = async () => {
    if (!newContent.trim()) return
    await api.post('/api/memories', { content: newContent.trim(), category: newCategory })
    setNewContent('')
    setAdding(false)
    refresh()
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5 p-6">
      <div className="flex flex-wrap items-center gap-2">
        <div className="glass flex min-w-52 flex-1 items-center gap-2 px-3 py-2">
          <Search size={14} className="shrink-0 text-ink-500" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search what Staxxy knows…"
            className="w-full bg-transparent text-sm outline-none placeholder:text-ink-500"
          />
        </div>
        <button
          onClick={() => setAdding(true)}
          className="flex items-center gap-1.5 rounded-xl border border-neon-500/30 bg-neon-600/15 px-3.5 py-2 text-sm text-neon-300 transition hover:bg-neon-600/25"
        >
          <Plus size={14} /> Add memory
        </button>
      </div>

      <div className="flex flex-wrap gap-1.5">
        {CATEGORIES.map((c) => (
          <button
            key={c}
            onClick={() => setCategory(c)}
            className={`rounded-full px-3 py-1 text-xs capitalize transition ${
              category === c
                ? 'border border-neon-500/40 bg-neon-600/25 text-neon-300'
                : 'border border-transparent text-ink-500 hover:text-ink-300'
            }`}
          >
            {c}
          </button>
        ))}
      </div>

      {adding && (
        <div className="glass-strong space-y-3 p-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold">New memory</h3>
            <button onClick={() => setAdding(false)} className="text-ink-500 hover:text-ink-100">
              <X size={15} />
            </button>
          </div>
          <textarea
            value={newContent}
            onChange={(e) => setNewContent(e.target.value)}
            placeholder="One self-contained fact, e.g. “Spydeyy prefers dark roast coffee.”"
            rows={2}
            className="w-full resize-none rounded-lg bg-void-900/70 p-3 text-sm outline-none placeholder:text-ink-500"
          />
          <div className="flex items-center gap-2">
            <select
              value={newCategory}
              onChange={(e) => setNewCategory(e.target.value as MemoryCategory)}
              className="rounded-lg bg-void-800/80 px-3 py-1.5 text-sm text-ink-300 outline-none"
            >
              {CATEGORIES.filter((c) => c !== 'all').map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
            <button
              onClick={() => void addMemory()}
              disabled={!newContent.trim()}
              className="rounded-lg bg-neon-600 px-4 py-1.5 text-sm text-white transition hover:bg-neon-500 disabled:opacity-30"
            >
              Save
            </button>
          </div>
        </div>
      )}

      <ul className="space-y-2">
        {filtered.map((m) => (
          <li key={m.id} className="glass group flex items-start gap-3 px-4 py-3">
            <span
              className={`mt-0.5 shrink-0 rounded-full border px-2 py-0.5 text-[10px] capitalize ${
                CATEGORY_COLORS[m.category]
              }`}
            >
              {m.category}
            </span>
            <div className="min-w-0 flex-1">
              {editingId === m.id ? (
                <textarea
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  onBlur={() => void saveEdit(m.id)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey) {
                      e.preventDefault()
                      void saveEdit(m.id)
                    }
                  }}
                  autoFocus
                  rows={2}
                  className="w-full resize-none rounded-lg bg-void-900/80 p-2 text-sm outline-none ring-1 ring-neon-500/40"
                />
              ) : (
                <p className="text-sm leading-relaxed">{m.content}</p>
              )}
              <div className="mt-1 flex items-center gap-2 text-[10px] text-ink-500">
                <span>importance {m.importance}/5</span>
                <span>·</span>
                <span>{m.source}</span>
                <span>·</span>
                <span>{m.created_at.slice(0, 10)}</span>
              </div>
            </div>
            <div className="flex shrink-0 items-center gap-1.5">
              <button
                onClick={() => void togglePin(m)}
                className={
                  m.pinned
                    ? 'text-neon-400'
                    : 'hidden text-ink-500 hover:text-neon-300 group-hover:block'
                }
                title={m.pinned ? 'Unpin' : 'Pin (always in context)'}
              >
                <Pin size={14} />
              </button>
              <button
                onClick={() => {
                  setEditingId(m.id)
                  setDraft(m.content)
                }}
                className="hidden text-ink-500 hover:text-neon-300 group-hover:block"
                title="Edit"
              >
                <Pencil size={14} />
              </button>
              <button
                onClick={() => void forget(m.id)}
                className="hidden text-ink-500 hover:text-red-400 group-hover:block"
                title="Forget"
              >
                <Trash2 size={14} />
              </button>
            </div>
          </li>
        ))}
        {filtered.length === 0 && (
          <p className="pt-6 text-center text-sm text-ink-500">
            {query
              ? 'No memories match that search.'
              : 'Staxxy has no memories yet — chat with her and she’ll start learning about you.'}
          </p>
        )}
      </ul>
    </div>
  )
}
