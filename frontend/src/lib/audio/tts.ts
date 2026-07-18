/** TTS playback with a Web Audio analyser feeding the hexagon. */
import { useAgentStore } from '../../stores/agent'
import { API_BASE } from '../env'

let ctx: AudioContext | null = null
let currentSource: AudioBufferSourceNode | null = null
let rafId = 0
let sinkId = '' // '' = system default speaker

function ensureCtx(): AudioContext {
  if (!ctx) ctx = new AudioContext()
  if (ctx.state === 'suspended') void ctx.resume()
  applySink(ctx)
  return ctx
}

function applySink(c: AudioContext) {
  const anyCtx = c as AudioContext & { setSinkId?: (id: string) => Promise<void> }
  if (typeof anyCtx.setSinkId === 'function') {
    void anyCtx.setSinkId(sinkId).catch(() => {
      /* device unplugged — falls back to default */
    })
  }
}

/** Route Staxxy's voice to a specific speaker ('' = system default). */
export function setOutputDevice(deviceId: string) {
  sinkId = deviceId
  if (ctx) applySink(ctx)
}

/** List available speakers. Labels appear once any getUserMedia was granted. */
export async function listOutputDevices(): Promise<{ deviceId: string; label: string }[]> {
  try {
    const devices = await navigator.mediaDevices.enumerateDevices()
    return devices
      .filter((d) => d.kind === 'audiooutput' && d.deviceId !== 'communications')
      .map((d, i) => ({
        deviceId: d.deviceId,
        label: d.label || `Speaker ${i + 1}`,
      }))
  } catch {
    return []
  }
}

/** Tell the backend when Staxxy is speaking so her ears don't hear herself. */
function notifySpeaking(speaking: boolean) {
  void fetch(`${API_BASE}/api/voice/speaking`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ speaking }),
  }).catch(() => {})
}

export function stopSpeaking() {
  if (currentSource) {
    try {
      currentSource.stop()
    } catch {
      /* already stopped */
    }
    currentSource = null
    notifySpeaking(false)
  }
  cancelAnimationFrame(rafId)
  const { setState, setAmplitude } = useAgentStore.getState()
  setAmplitude(0)
  if (useAgentStore.getState().state === 'speaking') setState('idle')
}

/** Fetch TTS audio for `text` and play it; hexagon pulses with the voice. */
export async function speak(text: string): Promise<void> {
  const trimmed = text.trim()
  if (!trimmed) return
  stopSpeaking()

  const res = await fetch(`${API_BASE}/api/voice/tts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text: trimmed }),
  })
  if (!res.ok) throw new Error(`TTS failed (${res.status})`)
  const buf = await res.arrayBuffer()

  const audioCtx = ensureCtx()
  const audioBuffer = await audioCtx.decodeAudioData(buf)

  const source = audioCtx.createBufferSource()
  source.buffer = audioBuffer
  const analyser = audioCtx.createAnalyser()
  analyser.fftSize = 256
  source.connect(analyser)
  analyser.connect(audioCtx.destination)

  const { setState, setAmplitude } = useAgentStore.getState()
  setState('speaking')
  currentSource = source
  notifySpeaking(true)

  const data = new Uint8Array(analyser.frequencyBinCount)
  const tick = () => {
    analyser.getByteFrequencyData(data)
    let sum = 0
    for (let i = 0; i < data.length; i++) sum += data[i]
    setAmplitude(Math.min(1, (sum / data.length / 255) * 2.2))
    rafId = requestAnimationFrame(tick)
  }
  tick()

  await new Promise<void>((resolve) => {
    source.onended = () => resolve()
    source.start()
  })

  cancelAnimationFrame(rafId)
  setAmplitude(0)
  if (useAgentStore.getState().state === 'speaking') setState('idle')
  currentSource = null
  notifySpeaking(false)
}
