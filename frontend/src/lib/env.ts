/** Runtime environment helpers — browser dev (Vite proxy) vs. Tauri shell. */

export const isTauri =
  typeof window !== 'undefined' &&
  ('__TAURI__' in window || location.hostname === 'tauri.localhost')

/** In the Tauri shell there is no Vite proxy — talk to the backend directly. */
export const API_BASE = isTauri ? 'http://127.0.0.1:8756' : ''

export const WS_URL = isTauri
  ? 'ws://127.0.0.1:8756/ws'
  : `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`

/** Bring the native window up from the tray (no-op in the browser). */
export async function showNativeWindow(): Promise<void> {
  const t = (window as unknown as { __TAURI__?: any }).__TAURI__
  const win = t?.window?.getCurrentWindow?.()
  if (!win) return
  try {
    await win.show()
    await win.unminimize()
    await win.setFocus()
  } catch {
    /* window API unavailable */
  }
}
