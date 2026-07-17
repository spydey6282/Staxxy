import { NavLink } from 'react-router-dom'
import {
  MessageSquare,
  Mic,
  LayoutDashboard,
  StickyNote,
  CheckSquare,
  FolderOpen,
  MonitorCog,
  Music,
  BarChart3,
  Brain,
  Puzzle,
  Workflow,
  Clock,
  Settings,
} from 'lucide-react'

const NAV = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/chat', label: 'Chat', icon: MessageSquare },
  { to: '/voice', label: 'Voice', icon: Mic },
  { to: '/notes', label: 'Notes', icon: StickyNote },
  { to: '/tasks', label: 'Tasks', icon: CheckSquare },
  { to: '/memory', label: 'Memory', icon: Brain },
  { to: '/files', label: 'Files', icon: FolderOpen, soon: true },
  { to: '/pc-control', label: 'PC Control', icon: MonitorCog, soon: true },
  { to: '/music', label: 'Music', icon: Music, soon: true },
  { to: '/analytics', label: 'Analytics', icon: BarChart3, soon: true },
  { to: '/plugins', label: 'Plugins', icon: Puzzle, soon: true },
  { to: '/automations', label: 'Automations', icon: Workflow, soon: true },
  { to: '/timeline', label: 'Timeline', icon: Clock, soon: true },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export function Sidebar() {
  return (
    <aside className="flex h-full w-56 shrink-0 flex-col gap-1 overflow-y-auto border-r border-neon-500/10 bg-void-900/60 p-3 backdrop-blur-xl">
      <div className="mb-3 flex items-center gap-2.5 px-2 pt-1">
        <img src="/staxxy.svg" alt="" className="h-8 w-8" />
        <div>
          <div className="text-lg font-bold leading-none tracking-wide neon-text">Staxxy</div>
          <div className="text-[10px] uppercase tracking-[0.2em] text-ink-500">AI companion</div>
        </div>
      </div>
      {NAV.map(({ to, label, icon: Icon, soon }) => (
        <NavLink
          key={to}
          to={to}
          end={to === '/'}
          className={({ isActive }) =>
            `group flex items-center gap-3 rounded-xl px-3 py-2 text-sm transition-all ${
              isActive
                ? 'bg-neon-600/20 text-neon-300 neon-glow border border-neon-500/30'
                : 'border border-transparent text-ink-300 hover:bg-void-700/60 hover:text-ink-100'
            }`
          }
        >
          <Icon size={17} className="shrink-0" />
          <span className="flex-1">{label}</span>
          {soon && (
            <span className="rounded-full bg-void-600/80 px-1.5 py-0.5 text-[9px] uppercase tracking-wider text-ink-500">
              soon
            </span>
          )}
        </NavLink>
      ))}
    </aside>
  )
}
