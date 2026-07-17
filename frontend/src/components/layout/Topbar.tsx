import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { Moon, Sun } from 'lucide-react'
import { StaxxyHexagon } from '../hexagon/StaxxyHexagon'
import { useAgentStore } from '../../stores/agent'
import { staxxyWS } from '../../lib/ws'
import { stopSpeaking } from '../../lib/audio/tts'

const TITLES: Record<string, string> = {
  '/': 'Dashboard',
  '/chat': 'Chat',
  '/voice': 'Voice',
  '/notes': 'Notes',
  '/tasks': 'Tasks',
  '/memory': 'Memory',
  '/files': 'Files',
  '/pc-control': 'PC Control',
  '/music': 'Music',
  '/analytics': 'Analytics',
  '/plugins': 'Plugins',
  '/automations': 'Automations',
  '/timeline': 'Timeline',
  '/settings': 'Settings',
}

export function Topbar() {
  const { pathname } = useLocation()
  const state = useAgentStore((s) => s.state)
  const setState = useAgentStore((s) => s.setState)
  const [connected, setConnected] = useState(false)

  useEffect(() => {
    const offA = staxxyWS.on('_connected', () => setConnected(true))
    const offB = staxxyWS.on('_disconnected', () => setConnected(false))
    return () => {
      offA()
      offB()
    }
  }, [])

  const toggleSleep = () => {
    if (state === 'sleeping') {
      setState('idle')
    } else {
      stopSpeaking()
      setState('sleeping')
    }
  }

  return (
    <header className="flex h-14 shrink-0 items-center justify-between border-b border-neon-500/10 bg-void-900/40 px-5 backdrop-blur-xl">
      <div className="flex items-center gap-3">
        <h1 className="text-base font-semibold tracking-wide">{TITLES[pathname] ?? 'Staxxy'}</h1>
        <span
          className={`inline-block h-2 w-2 rounded-full ${
            connected ? 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.8)]' : 'bg-red-500'
          }`}
          title={connected ? 'Connected' : 'Reconnecting…'}
        />
      </div>
      <div className="flex items-center gap-3">
        <span className="text-xs capitalize tracking-wider text-ink-500">{state}</span>
        <StaxxyHexagon size={36} />
        <button
          onClick={toggleSleep}
          className="rounded-lg border border-neon-500/20 p-1.5 text-ink-300 transition hover:bg-void-700 hover:text-neon-300"
          title={state === 'sleeping' ? 'Wake Staxxy' : 'Put Staxxy to sleep'}
        >
          {state === 'sleeping' ? <Sun size={15} /> : <Moon size={15} />}
        </button>
      </div>
    </header>
  )
}
