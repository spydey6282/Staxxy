import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Pin, Plus, Trash2, X } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import { api } from '../lib/api'
import type { Note } from '../lib/types'

export function NotesPage() {
  const queryClient = useQueryClient()
  const [editing, setEditing] = useState<Note | null>(null)
  const [draftTitle, setDraftTitle] = useState('')
  const [draftBody, setDraftBody] = useState('')

  const { data: notes } = useQuery({
    queryKey: ['notes'],
    queryFn: () => api.get<Note[]>('/api/notes'),
  })

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['notes'] })
    queryClient.invalidateQueries({ queryKey: ['dashboard'] })
  }

  const openNew = async () => {
    const note = await api.post<Note>('/api/notes', { title: 'Untitled', body: '' })
    refresh()
    openEditor(note)
  }

  const openEditor = (note: Note) => {
    setEditing(note)
    setDraftTitle(note.title)
    setDraftBody(note.body)
  }

  const saveAndClose = async () => {
    if (!editing) return
    await api.patch(`/api/notes/${editing.id}`, { title: draftTitle, body: draftBody })
    setEditing(null)
    refresh()
  }

  const togglePin = async (note: Note) => {
    await api.patch(`/api/notes/${note.id}`, { pinned: !note.pinned })
    refresh()
  }

  const remove = async (id: number) => {
    await api.delete(`/api/notes/${id}`)
    if (editing?.id === id) setEditing(null)
    refresh()
  }

  return (
    <div className="mx-auto max-w-5xl space-y-5 p-6">
      <button
        onClick={() => void openNew()}
        className="flex items-center gap-2 rounded-xl border border-neon-500/30 bg-neon-600/15 px-4 py-2 text-sm text-neon-300 transition hover:bg-neon-600/25 neon-glow"
      >
        <Plus size={15} /> New note
      </button>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {(notes ?? []).map((n) => (
          <div
            key={n.id}
            onClick={() => openEditor(n)}
            className="glass group relative cursor-pointer p-4 transition hover:border-neon-500/35"
          >
            <div className="mb-2 flex items-start justify-between gap-2">
              <h3 className="min-w-0 flex-1 truncate text-sm font-semibold">{n.title}</h3>
              <div className="flex shrink-0 gap-1.5">
                <button
                  onClick={(e) => {
                    e.stopPropagation()
                    void togglePin(n)
                  }}
                  className={n.pinned ? 'text-neon-400' : 'hidden text-ink-500 hover:text-neon-300 group-hover:block'}
                >
                  <Pin size={13} />
                </button>
                <button
                  onClick={(e) => {
                    e.stopPropagation()
                    void remove(n.id)
                  }}
                  className="hidden text-ink-500 hover:text-red-400 group-hover:block"
                >
                  <Trash2 size={13} />
                </button>
              </div>
            </div>
            <div className="prose prose-invert prose-sm line-clamp-5 max-h-32 max-w-none overflow-hidden text-xs text-ink-300 [&_p]:my-0.5">
              <ReactMarkdown>{n.body || '_empty_'}</ReactMarkdown>
            </div>
            <div className="mt-2 text-[10px] text-ink-500">{n.updated_at.slice(0, 16)}</div>
          </div>
        ))}
        {(notes ?? []).length === 0 && (
          <p className="col-span-full pt-6 text-center text-sm text-ink-500">
            No notes yet. Create one, or ask Staxxy to save something for you.
          </p>
        )}
      </div>

      {/* Editor modal */}
      {editing && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-void-950/70 backdrop-blur-sm"
          onClick={() => void saveAndClose()}
        >
          <div
            className="glass-strong flex h-[70vh] w-full max-w-2xl flex-col p-5"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-3 flex items-center gap-3">
              <input
                value={draftTitle}
                onChange={(e) => setDraftTitle(e.target.value)}
                className="flex-1 bg-transparent text-lg font-semibold outline-none placeholder:text-ink-500"
                placeholder="Note title"
              />
              <button
                onClick={() => void saveAndClose()}
                className="rounded-lg p-1.5 text-ink-300 transition hover:bg-void-700"
                title="Save & close"
              >
                <X size={17} />
              </button>
            </div>
            <textarea
              value={draftBody}
              onChange={(e) => setDraftBody(e.target.value)}
              placeholder="Write in markdown…"
              className="min-h-0 flex-1 resize-none rounded-xl bg-void-900/70 p-4 font-mono text-sm leading-relaxed outline-none placeholder:text-ink-500"
            />
            <p className="mt-2 text-[10px] text-ink-500">
              Markdown supported · saves when you close
            </p>
          </div>
        </div>
      )}
    </div>
  )
}
