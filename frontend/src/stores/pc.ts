/** PC store — tool calls pending Spydeyy's approval. */
import { create } from 'zustand'
import type { PendingConfirm } from '../lib/types'

interface PcStore {
  pending: PendingConfirm[]
  add: (p: PendingConfirm) => void
  remove: (id: string) => void
}

export const usePcStore = create<PcStore>((set) => ({
  pending: [],
  add: (p) =>
    set((s) => (s.pending.some((x) => x.id === p.id) ? s : { pending: [...s.pending, p] })),
  remove: (id) => set((s) => ({ pending: s.pending.filter((x) => x.id !== id) })),
}))
