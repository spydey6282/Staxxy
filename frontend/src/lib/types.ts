/** Shared API + domain types. */

export interface Conversation {
  id: number
  title: string
  created_at: string
  updated_at: string
}

export interface ChatMessage {
  id: number
  role: 'user' | 'assistant'
  content: string
  meta?: string | null
  created_at: string
}

export interface Task {
  id: number
  title: string
  notes: string
  due: string | null
  priority: 'low' | 'medium' | 'high'
  status: 'open' | 'done'
  created_at: string
  completed_at: string | null
}

export interface Note {
  id: number
  title: string
  body: string
  tags: string[]
  pinned: number
  created_at: string
  updated_at: string
}

export type MemoryCategory =
  | 'identity'
  | 'preference'
  | 'project'
  | 'goal'
  | 'habit'
  | 'fact'
  | 'correction'

export interface Memory {
  id: number
  category: MemoryCategory
  content: string
  importance: number
  pinned: number
  source: string
  created_at: string
  updated_at: string
}

export interface Activity {
  id: number
  kind: string
  summary: string
  detail: string | null
  created_at: string
}

export interface DashboardData {
  user_name: string
  day_part: 'morning' | 'afternoon' | 'evening' | 'night'
  date: string
  tasks: Pick<Task, 'id' | 'title' | 'due' | 'priority'>[]
  notes: Pick<Note, 'id' | 'title' | 'updated_at'>[]
  counts: { open_tasks: number; notes: number; memories: number; conversations: number }
  activity: Activity[]
}

export interface ProviderStatus {
  active: string
  chat_model: string
  ollama: { available: boolean; models: string[] }
  anthropic: { available: boolean }
  gemini: { available: boolean }
}

export interface AudioDevices {
  inputs: { index: number; name: string; default: boolean; hostapi: string }[]
  selected: number | null
}

export type Settings = Record<string, string>

export type AgentState = 'idle' | 'listening' | 'thinking' | 'speaking' | 'sleeping'

/** A tool call waiting for Spydeyy's approval (WS `tool_confirm`). */
export interface PendingConfirm {
  id: string
  conversation_id: number
  name: string
  arguments: Record<string, unknown>
  summary: string
  timeout_s: number
  /** Date.now() when received — drives the countdown. */
  received_at: number
}
