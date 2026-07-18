/** Speech-to-text via the backend's local Whisper (works in browser AND the
 * native window — no Web Speech API dependency). Push-to-talk. */
import { API_BASE } from '../env'

export interface SttSession {
  stop: () => void
}

/** Kept for API compatibility: backend STT is always "supported" — the
 * backend reports an honest error if the mic is unusable. */
export function sttSupported(): boolean {
  return true
}

/**
 * Start listening via the backend mic. Calls onFinal exactly once with the
 * transcript (empty string if nothing was heard). There are no live partials
 * with Whisper; onInterim fires once with a listening hint.
 */
export function startStt(
  onInterim: (text: string) => void,
  onFinal: (text: string) => void,
  onError: (message: string) => void,
): SttSession | null {
  let cancelled = false
  onInterim('')

  void (async () => {
    try {
      const res = await fetch(`${API_BASE}/api/voice/listen`, { method: 'POST' })
      const data = (await res.json()) as { ok: boolean; text?: string; error?: string }
      if (cancelled) return
      if (!data.ok) {
        onError(data.error ?? 'Speech input failed.')
        onFinal('')
        return
      }
      onFinal((data.text ?? '').trim())
    } catch {
      if (!cancelled) {
        onError("Couldn't reach Staxxy's ears — is the backend running?")
        onFinal('')
      }
    }
  })()

  return {
    stop: () => {
      // Recording stops on silence server-side; stop just ignores the result.
      cancelled = true
      onFinal('')
    },
  }
}
