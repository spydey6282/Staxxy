/** Agent store — drives the hexagon. Amplitude comes from live audio analysers. */
import { create } from 'zustand'
import type { AgentState } from '../lib/types'

interface AgentStore {
  state: AgentState
  /** 0..1 — live audio amplitude while listening/speaking */
  amplitude: number
  setState: (s: AgentState) => void
  setAmplitude: (a: number) => void
}

export const useAgentStore = create<AgentStore>((set) => ({
  state: 'idle',
  amplitude: 0,
  setState: (state) => set({ state }),
  setAmplitude: (amplitude) => set({ amplitude }),
}))
