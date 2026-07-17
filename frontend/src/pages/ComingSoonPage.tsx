import { useLocation } from 'react-router-dom'
import { Sparkles } from 'lucide-react'

const DESCRIPTIONS: Record<string, string> = {
  '/files': 'Browse, organize and let Staxxy tidy your folders.',
  '/pc-control': 'Open apps, run commands (with confirmation), control your PC.',
  '/music': 'Spotify control — play, queue, and vibe.',
  '/analytics': 'Insights about your time, tasks and habits.',
  '/plugins': 'Extend Staxxy with plugins and MCP servers.',
  '/automations': 'Routines and triggers that run on their own.',
  '/timeline': 'A living history of everything you and Staxxy did.',
}

export function ComingSoonPage() {
  const { pathname } = useLocation()
  return (
    <div className="flex h-full flex-col items-center justify-center gap-4 p-8 text-center">
      <div className="glass flex h-16 w-16 items-center justify-center rounded-2xl neon-glow">
        <Sparkles className="text-neon-400" size={26} />
      </div>
      <h2 className="text-xl font-semibold">Coming in Phase 2</h2>
      <p className="max-w-sm text-sm text-ink-500">
        {DESCRIPTIONS[pathname] ?? 'This part of Staxxy is on the roadmap.'}
      </p>
    </div>
  )
}
