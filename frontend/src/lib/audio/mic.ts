/** Microphone capture — amplitude only (drives the hexagon while listening). */
import { useAgentStore } from '../../stores/agent'

let stream: MediaStream | null = null
let micCtx: AudioContext | null = null
let rafId = 0

export async function startMicMeter(): Promise<boolean> {
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true })
  } catch {
    return false
  }
  micCtx = new AudioContext()
  const source = micCtx.createMediaStreamSource(stream)
  const analyser = micCtx.createAnalyser()
  analyser.fftSize = 256
  source.connect(analyser)

  const { setAmplitude } = useAgentStore.getState()
  const data = new Uint8Array(analyser.frequencyBinCount)
  const tick = () => {
    analyser.getByteFrequencyData(data)
    let sum = 0
    for (let i = 0; i < data.length; i++) sum += data[i]
    setAmplitude(Math.min(1, (sum / data.length / 255) * 2.8))
    rafId = requestAnimationFrame(tick)
  }
  tick()
  return true
}

export function stopMicMeter() {
  cancelAnimationFrame(rafId)
  stream?.getTracks().forEach((t) => t.stop())
  stream = null
  void micCtx?.close()
  micCtx = null
  useAgentStore.getState().setAmplitude(0)
}
