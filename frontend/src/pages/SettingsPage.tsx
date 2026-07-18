import { useEffect, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { KeyRound, RefreshCw, Volume2 } from 'lucide-react'
import { toast } from 'sonner'
import { api } from '../lib/api'
import type { ProviderStatus, Settings } from '../lib/types'
import { speak } from '../lib/audio/tts'

export function SettingsPage() {
  const queryClient = useQueryClient()
  const [local, setLocal] = useState<Settings>({})
  const [apiKey, setApiKey] = useState('')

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
  const { data: keyStatus } = useQuery({
    queryKey: ['secret', 'anthropic_api_key'],
    queryFn: () => api.get<{ set: boolean }>('/api/settings/secrets/anthropic_api_key'),
  })

  useEffect(() => {
    if (settings) setLocal(settings)
  }, [settings])

  const save = async (patch: Settings) => {
    const next = { ...local, ...patch }
    setLocal(next)
    await api.patch('/api/settings', { values: patch })
    queryClient.invalidateQueries({ queryKey: ['settings'] })
    queryClient.invalidateQueries({ queryKey: ['providers'] })
    queryClient.invalidateQueries({ queryKey: ['dashboard'] })
  }

  const saveKey = async () => {
    if (!apiKey.trim()) return
    await api.post('/api/settings/secrets', { name: 'anthropic_api_key', value: apiKey.trim() })
    setApiKey('')
    toast.success('API key saved to Windows Credential Manager')
    queryClient.invalidateQueries({ queryKey: ['secret', 'anthropic_api_key'] })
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
            value={field('provider')}
            onChange={(e) => void save({ provider: e.target.value })}
            className="flex-1 rounded-lg bg-void-800/80 px-3 py-2 text-sm outline-none"
          >
            <option value="ollama">Ollama (local)</option>
            <option value="anthropic">Anthropic (cloud)</option>
          </select>
        </div>

        {field('provider') === 'ollama' && (
          <>
            <div className="flex items-center gap-3 text-sm">
              <span className="w-24 text-xs text-ink-500">Model</span>
              <select
                value={field('chat_model')}
                onChange={(e) => void save({ chat_model: e.target.value })}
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

        {field('provider') === 'anthropic' && (
          <>
            <div className="flex items-center gap-3 text-sm">
              <span className="w-24 text-xs text-ink-500">Model</span>
              <input
                value={field('chat_model')}
                onChange={(e) => setLocal({ ...local, chat_model: e.target.value })}
                onBlur={(e) => void save({ chat_model: e.target.value })}
                placeholder="claude-opus-4-8"
                className="flex-1 rounded-lg bg-void-800/80 px-3 py-2 text-sm outline-none"
              />
            </div>
            <div className="flex items-center gap-2">
              <KeyRound size={14} className="shrink-0 text-ink-500" />
              <input
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder={
                  keyStatus?.set ? 'Key saved ✓ — paste to replace' : 'Paste Anthropic API key…'
                }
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
            <p className="text-xs text-ink-500">
              Stored in Windows Credential Manager — never written to the database.
            </p>
          </>
        )}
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
