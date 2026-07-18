import { useEffect, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { KeyRound, Mic, RefreshCw, Volume2 } from 'lucide-react'
import { toast } from 'sonner'
import { api } from '../lib/api'
import type { AudioDevices, ProviderStatus, Settings } from '../lib/types'
import { listOutputDevices, setOutputDevice, speak } from '../lib/audio/tts'

/** Per-cloud-provider key config so the UI stays generic. */
const CLOUD_KEYS: Record<string, { secret: string; placeholder: string; hint: string }> = {
  anthropic: {
    secret: 'anthropic_api_key',
    placeholder: 'Paste Anthropic API key…',
    hint: 'Stored in Windows Credential Manager — never written to the database.',
  },
  gemini: {
    secret: 'gemini_api_key',
    placeholder: 'Paste Gemini API key…',
    hint: 'Free key at aistudio.google.com/apikey — stored in Windows Credential Manager.',
  },
}

const DEFAULT_MODELS: Record<string, string> = {
  anthropic: 'claude-opus-4-8',
  gemini: 'gemini-2.5-flash',
}

export function SettingsPage() {
  const queryClient = useQueryClient()
  const [local, setLocal] = useState<Settings>({})
  const [apiKey, setApiKey] = useState('')
  const [speakers, setSpeakers] = useState<{ deviceId: string; label: string }[]>([])

  const { data: settings } = useQuery({
    queryKey: ['settings'],
    queryFn: () => api.get<Settings>('/api/settings'),
  })
  const { data: providers, refetch: refetchProviders } = useQuery({
    queryKey: ['providers'],
    queryFn: () => api.get<ProviderStatus>('/api/settings/providers'),
  })
  const { data: voices } = useQuery({
    queryKey: ['voices'],
    queryFn: () => api.get<{ voices: string[] }>('/api/voice/voices'),
  })
  const { data: mics } = useQuery({
    queryKey: ['audio-devices'],
    queryFn: () => api.get<AudioDevices>('/api/voice/devices'),
  })

  const provider = local.provider ?? ''
  const cloud = CLOUD_KEYS[provider]
  const { data: keyStatus } = useQuery({
    queryKey: ['secret', cloud?.secret ?? 'none'],
    queryFn: () => api.get<{ set: boolean }>(`/api/settings/secrets/${cloud!.secret}`),
    enabled: !!cloud,
  })

  useEffect(() => {
    if (settings) setLocal(settings)
  }, [settings])

  // Speaker labels need one granted getUserMedia; ask quietly, then release.
  useEffect(() => {
    void (async () => {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
        stream.getTracks().forEach((t) => t.stop())
      } catch {
        /* labels stay generic without permission — fine */
      }
      setSpeakers(await listOutputDevices())
    })()
  }, [])

  const save = async (patch: Settings) => {
    const next = { ...local, ...patch }
    setLocal(next)
    await api.patch('/api/settings', { values: patch })
    queryClient.invalidateQueries({ queryKey: ['settings'] })
    queryClient.invalidateQueries({ queryKey: ['providers'] })
    queryClient.invalidateQueries({ queryKey: ['dashboard'] })
  }

  const switchProvider = async (name: string) => {
    // Remember the model you were on, restore the one you last used with the
    // new brain. Memory lives in SQLite and survives every switch + restart.
    const patch: Settings = { provider: name }
    const current = local.provider
    if (current && local.chat_model) patch[`model_${current}`] = local.chat_model
    const remembered = local[`model_${name}`]
    patch.chat_model =
      remembered && remembered.trim() ? remembered : (DEFAULT_MODELS[name] ?? '')
    if (name === 'ollama' && providers?.ollama.models?.length) {
      // Only fall back if the remembered model isn't installed anymore.
      if (!providers.ollama.models.includes(patch.chat_model)) {
        patch.chat_model = providers.ollama.models.includes('llama3.1:8b')
          ? 'llama3.1:8b'
          : providers.ollama.models[0]
      }
    }
    await save(patch)
  }

  const saveModel = async (model: string) => {
    // Persist both the active model and the per-provider memory of it.
    const patch: Settings = { chat_model: model }
    if (provider) patch[`model_${provider}`] = model
    await save(patch)
  }

  const saveKey = async () => {
    if (!apiKey.trim() || !cloud) return
    await api.post('/api/settings/secrets', { name: cloud.secret, value: apiKey.trim() })
    setApiKey('')
    toast.success('API key saved to Windows Credential Manager')
    queryClient.invalidateQueries({ queryKey: ['secret', cloud.secret] })
    queryClient.invalidateQueries({ queryKey: ['providers'] })
  }

  const field = (key: string) => local[key] ?? ''

  return (
    <div className="mx-auto max-w-2xl space-y-5 p-6">
      {/* Identity */}
      <section className="glass space-y-3 p-5">
        <h3 className="text-sm font-semibold uppercase tracking-widest text-ink-300">You</h3>
        <label className="block text-sm">
          <span className="mb-1 block text-xs text-ink-500">What Staxxy calls you</span>
          <input
            value={field('user_name')}
            onChange={(e) => setLocal({ ...local, user_name: e.target.value })}
            onBlur={(e) => void save({ user_name: e.target.value })}
            className="w-full rounded-lg bg-void-800/80 px-3 py-2 text-sm outline-none focus:ring-1 focus:ring-neon-500/50"
          />
        </label>
      </section>

      {/* AI provider */}
      <section className="glass space-y-3 p-5">
        <header className="flex items-center justify-between">
          <h3 className="text-sm font-semibold uppercase tracking-widest text-ink-300">
            AI brain
          </h3>
          <button
            onClick={() => void refetchProviders()}
            className="flex items-center gap-1 text-xs text-neon-400 hover:underline"
          >
            <RefreshCw size={12} /> Refresh
          </button>
        </header>

        <div className="flex items-center gap-3 text-sm">
          <span className="w-24 text-xs text-ink-500">Provider</span>
          <select
            value={provider}
            onChange={(e) => void switchProvider(e.target.value)}
            className="flex-1 rounded-lg bg-void-800/80 px-3 py-2 text-sm outline-none"
          >
            <option value="ollama">Ollama (local, private)</option>
            <option value="gemini">Google Gemini (cloud, free key)</option>
            <option value="anthropic">Anthropic Claude (cloud)</option>
          </select>
        </div>

        {provider === 'ollama' && (
          <>
            <div className="flex items-center gap-3 text-sm">
              <span className="w-24 text-xs text-ink-500">Model</span>
              <select
                value={field('chat_model')}
                onChange={(e) => void saveModel(e.target.value)}
                className="flex-1 rounded-lg bg-void-800/80 px-3 py-2 text-sm outline-none"
              >
                {(providers?.ollama.models ?? [field('chat_model')]).map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>
            <p className="text-xs text-ink-500">
              Ollama:{' '}
              {providers?.ollama.available ? (
                <span className="text-emerald-400">running</span>
              ) : (
                <span className="text-red-400">
                  not reachable — launch the Ollama app or run `ollama serve`
                </span>
              )}
            </p>
          </>
        )}

        {cloud && (
          <>
            <div className="flex items-center gap-3 text-sm">
              <span className="w-24 text-xs text-ink-500">Model</span>
              <input
                value={field('chat_model')}
                onChange={(e) => setLocal({ ...local, chat_model: e.target.value })}
                onBlur={(e) => void saveModel(e.target.value)}
                placeholder={DEFAULT_MODELS[provider]}
                className="flex-1 rounded-lg bg-void-800/80 px-3 py-2 text-sm outline-none"
              />
            </div>
            <div className="flex items-center gap-2">
              <KeyRound size={14} className="shrink-0 text-ink-500" />
              <input
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder={keyStatus?.set ? 'Key saved ✓ — paste to replace' : cloud.placeholder}
                className="flex-1 rounded-lg bg-void-800/80 px-3 py-2 text-sm outline-none"
              />
              <button
                onClick={() => void saveKey()}
                disabled={!apiKey.trim()}
                className="rounded-lg bg-neon-600 px-3 py-2 text-sm text-white transition hover:bg-neon-500 disabled:opacity-30"
              >
                Save
              </button>
            </div>
            <p className="text-xs text-ink-500">{cloud.hint}</p>
          </>
        )}
        <p className="text-xs text-ink-500">
          Memories, tasks and notes live in Staxxy&rsquo;s local database — switching brains
          never loses them.
        </p>
      </section>

      {/* Audio devices */}
      <section className="glass space-y-3 p-5">
        <h3 className="text-sm font-semibold uppercase tracking-widest text-ink-300">
          Audio devices
        </h3>
        <div className="flex items-center gap-3 text-sm">
          <span className="flex w-24 items-center gap-1 text-xs text-ink-500">
            <Mic size={12} /> Microphone
          </span>
          <select
            value={field('input_device')}
            onChange={(e) => void save({ input_device: e.target.value })}
            className="flex-1 rounded-lg bg-void-800/80 px-3 py-2 text-sm outline-none"
          >
            <option value="">System default</option>
            {(mics?.inputs ?? []).map((d) => (
              <option key={d.index} value={String(d.index)}>
                {d.name}
                {d.default ? ' (default)' : ''}
              </option>
            ))}
          </select>
        </div>
        <p className="text-xs text-ink-500">
          &ldquo;Hey Staxxy&rdquo; and push-to-talk listen only on this microphone. Changes
          apply instantly — no restart needed.
        </p>
        <div className="flex items-center gap-3 text-sm">
          <span className="flex w-24 items-center gap-1 text-xs text-ink-500">
            <Volume2 size={12} /> Speaker
          </span>
          <select
            value={field('output_device')}
            onChange={(e) => {
              setOutputDevice(e.target.value)
              void save({ output_device: e.target.value })
            }}
            className="flex-1 rounded-lg bg-void-800/80 px-3 py-2 text-sm outline-none"
          >
            <option value="">System default</option>
            {speakers
              .filter((s) => s.deviceId && s.deviceId !== 'default')
              .map((s) => (
                <option key={s.deviceId} value={s.deviceId}>
                  {s.label}
                </option>
              ))}
          </select>
        </div>
        <p className="text-xs text-ink-500">Where Staxxy&rsquo;s voice comes out.</p>
      </section>

      {/* Voice */}
      <section className="glass space-y-3 p-5">
        <h3 className="text-sm font-semibold uppercase tracking-widest text-ink-300">Voice</h3>
        <div className="flex items-center gap-3 text-sm">
          <span className="w-24 text-xs text-ink-500">Voice</span>
          <select
            value={field('tts_voice')}
            onChange={(e) => void save({ tts_voice: e.target.value })}
            className="flex-1 rounded-lg bg-void-800/80 px-3 py-2 text-sm outline-none"
          >
            {(voices?.voices ?? [field('tts_voice')]).map((v) => (
              <option key={v} value={v}>
                {v}
              </option>
            ))}
          </select>
          <button
            onClick={() => void speak("Hey Spydeyy, this is how I sound. Pretty nice, right?")}
            className="rounded-lg border border-neon-500/30 p-2 text-neon-300 transition hover:bg-neon-600/20"
            title="Preview voice"
          >
            <Volume2 size={15} />
          </button>
        </div>
        <div className="flex items-center gap-3 text-sm">
          <span className="w-24 text-xs text-ink-500">Rate</span>
          <select
            value={field('tts_rate')}
            onChange={(e) => void save({ tts_rate: e.target.value })}
            className="flex-1 rounded-lg bg-void-800/80 px-3 py-2 text-sm outline-none"
          >
            <option value="-10%">Slower</option>
            <option value="+0%">Normal</option>
            <option value="+8%">Slightly fast</option>
            <option value="+20%">Fast</option>
          </select>
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={field('auto_speak') === 'true'}
            onChange={(e) => void save({ auto_speak: String(e.target.checked) })}
            className="accent-neon-500"
          />
          Speak replies aloud automatically
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={field('wake_word') === 'true'}
            onChange={(e) => void save({ wake_word: String(e.target.checked) })}
            className="accent-neon-500"
          />
          Always listen for &ldquo;Hey Staxxy&rdquo;
        </label>
        <p className="text-xs text-ink-500">
          Wake word + speech-to-text run fully on your PC — no audio ever leaves it.
        </p>
      </section>

      {/* Breaks */}
      <section className="glass space-y-3 p-5">
        <h3 className="text-sm font-semibold uppercase tracking-widest text-ink-300">
          Break reminders
        </h3>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={field('break_reminders') === 'true'}
            onChange={(e) => void save({ break_reminders: String(e.target.checked) })}
            className="accent-neon-500"
          />
          Remind me to take breaks
        </label>
        <div className="flex items-center gap-3 text-sm">
          <span className="w-24 text-xs text-ink-500">Every</span>
          <select
            value={field('break_interval_min')}
            onChange={(e) => void save({ break_interval_min: e.target.value })}
            className="flex-1 rounded-lg bg-void-800/80 px-3 py-2 text-sm outline-none"
          >
            <option value="25">25 minutes</option>
            <option value="50">50 minutes</option>
            <option value="90">90 minutes</option>
          </select>
        </div>
      </section>
    </div>
  )
}
