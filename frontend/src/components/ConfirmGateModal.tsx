/** Global approval modal — Staxxy asks permission before risky PC actions. */
import { useEffect, useState } from 'react'
import { ShieldAlert } from 'lucide-react'
import { staxxyWS } from '../lib/ws'
import { usePcStore } from '../stores/pc'

export function ConfirmGateModal() {
  const pending = usePcStore((s) => s.pending)
  const remove = usePcStore((s) => s.remove)
  const current = pending[0]
  const [now, setNow] = useState(Date.now())

  useEffect(() => {
    if (!current) return
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [current])

  if (!current) return null

  const secondsLeft = Math.max(
    0,
    Math.ceil((current.received_at + current.timeout_s * 1000 - now) / 1000),
  )
  if (secondsLeft === 0) {
    // Timed out locally — backend auto-denies; just dismiss.
    remove(current.id)
    return null
  }

  const decide = (approved: boolean) => {
    staxxyWS.send({ type: 'tool_decision', id: current.id, approved })
    remove(current.id)
  }

  const command =
    current.name === 'run_command' ? String(current.arguments.command ?? '') : null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-void-950/70 p-4 backdrop-blur-sm">
      <div className="glass-strong w-full max-w-md space-y-4 p-5">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-neon-600/20 p-2 text-neon-300">
            <ShieldAlert size={20} />
          </div>
          <div>
            <h2 className="text-base font-semibold">Staxxy wants to act</h2>
            <p className="text-xs text-ink-500">Approve or deny — auto-denies in {secondsLeft}s</p>
          </div>
        </div>

        <p className="text-sm text-ink-100">{current.summary}</p>

        {command !== null ? (
          <pre className="overflow-x-auto rounded-lg bg-void-900/80 p-3 font-mono text-xs text-neon-300">
            {command}
          </pre>
        ) : (
          Object.keys(current.arguments).length > 0 && (
            <pre className="overflow-x-auto rounded-lg bg-void-900/80 p-3 font-mono text-xs text-ink-300">
              {JSON.stringify(current.arguments, null, 2)}
            </pre>
          )
        )}

        <div className="flex justify-end gap-2">
          <button
            onClick={() => decide(false)}
            className="rounded-xl px-4 py-2 text-sm text-ink-300 transition hover:bg-void-700"
          >
            Deny
          </button>
          <button
            onClick={() => decide(true)}
            className="rounded-xl bg-neon-600 px-4 py-2 text-sm text-white transition hover:bg-neon-500 neon-glow"
          >
            Approve
          </button>
        </div>
      </div>
    </div>
  )
}
