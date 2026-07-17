/** Speech-to-text via the Web Speech API — feature-detected, push-to-talk. */

type SpeechRecognitionCtor = new () => any

function getRecognitionCtor(): SpeechRecognitionCtor | null {
  const w = window as any
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null
}

export function sttSupported(): boolean {
  return getRecognitionCtor() !== null
}

export interface SttSession {
  stop: () => void
}

/**
 * Start listening. Calls onInterim with live partials and onFinal exactly once
 * with the final transcript (empty string if nothing was heard).
 */
export function startStt(
  onInterim: (text: string) => void,
  onFinal: (text: string) => void,
  onError: (message: string) => void,
): SttSession | null {
  const Ctor = getRecognitionCtor()
  if (!Ctor) {
    onError('Speech recognition is not available in this browser. Try Edge or Chrome.')
    return null
  }
  const rec = new Ctor()
  rec.lang = 'en-US'
  rec.interimResults = true
  rec.continuous = false

  let finalText = ''
  let finished = false
  const finish = () => {
    if (finished) return
    finished = true
    onFinal(finalText.trim())
  }

  rec.onresult = (ev: any) => {
    let interim = ''
    for (let i = ev.resultIndex; i < ev.results.length; i++) {
      const r = ev.results[i]
      if (r.isFinal) finalText += r[0].transcript
      else interim += r[0].transcript
    }
    onInterim((finalText + interim).trim())
  }
  rec.onerror = (ev: any) => {
    if (ev.error === 'no-speech' || ev.error === 'aborted') return finish()
    onError(
      ev.error === 'not-allowed'
        ? 'Microphone access was denied. Allow it in browser settings.'
        : `Speech recognition error: ${ev.error}`,
    )
    finish()
  }
  rec.onend = finish
  rec.start()

  return { stop: () => rec.stop() }
}
