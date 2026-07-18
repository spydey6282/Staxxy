<div align="center">

# ⬡ Staxxy

**Your AI desktop companion — local-first, voice-driven, always there.**

*Say "Hey Staxxy" and she wakes up, listens, and gets it done.*

[![Download](https://img.shields.io/badge/⬇_Download-Staxxy_v0.2.1_for_Windows-a855f7?style=for-the-badge)](https://github.com/spydey6282/Staxxy/releases/latest/download/Staxxy_0.2.1_x64-setup.exe)

[All releases](https://github.com/spydey6282/Staxxy/releases) · Windows 10/11 x64 · per-user install, no admin needed

</div>

---

## ✨ What she can do

### 🎙️ Truly hands-free voice
Say **"Hey Staxxy"** from anywhere — even with the window closed to the tray:

1. Her window rises from the system tray
2. If you paused, she asks *"Yes? What do you need?"* out loud
3. She waits up to **20 seconds** for you to start — then listens for **as long as you keep talking**, riding out natural pauses, and only answers when you're done
4. Talking too much? Say **"Stop, Staxxy"** while she speaks and she goes quiet instantly

No buttons. No clicks. The wake word (Vosk) and speech-to-text (Whisper) run **100% offline on your PC** — no audio ever leaves it. She even mutes her own ears while speaking so she never wakes herself.

### 🧠 Three brains, one memory
Pick your AI in Settings — your memories, tasks, and notes live in Staxxy's local database and **survive every switch**. She even remembers which model you last used with each brain:

| Provider | Cost | Privacy |
|---|---|---|
| **Ollama** (default) | free | 100% local — nothing leaves your PC |
| **Google Gemini** | free API key | cloud (chat only) |
| **Anthropic Claude** | paid API key | cloud (chat only) |

Gemini's free key takes 30 seconds at [aistudio.google.com/apikey](https://aistudio.google.com/apikey). API keys are stored in **Windows Credential Manager** — never in a file, never in the database.

### 🖥️ PC control with a safety net
- *"Open Spotify"* · *"Open youtube.com"* · *"What's running?"* · *"Close notepad"*
- Terminal commands run **only after you click Approve** in a popup — that gate cannot be turned off
- Risky actions (like force-closing apps) ask first too (configurable)
- Every action lands in a visible activity log

### 💬 Everything else
- **Chat** — streaming replies, tool calls, conversation history
- **Memory** — she extracts and remembers facts about you automatically (hybrid FTS + embedding search)
- **Tasks & notes** — "remind me to..." / "note this down..." just work
- **Dashboard** — greeting, briefing, stats, recent activity
- **Voice replies** — natural TTS with a live audio-reactive hexagon avatar
- **Break reminders** — she nags you to stretch (lovingly)

### 🎛️ Your hardware, your choice
Settings lets you pick **which microphone** she listens on and **which speaker** she talks through — handy with headsets, USB mics, or multi-monitor audio setups. Changes apply instantly.

## 🚀 Getting started

1. **[Download the installer](https://github.com/spydey6282/Staxxy/releases/latest/download/Staxxy_0.2.1_x64-setup.exe)** and run it — the Python backend is bundled, no terminal needed.
2. Pick a brain:
   - **Local (private):** install [Ollama](https://ollama.com), then:
     ```
     ollama pull llama3.1:8b
     ollama pull nomic-embed-text
     ```
   - **Cloud (easy):** grab a free [Gemini key](https://aistudio.google.com/apikey) and paste it in Settings → AI brain
3. Launch Staxxy and say **"Hey Staxxy"**. That's it.

> First wake-word use needs the Vosk model in `%LOCALAPPDATA%\staxxy\models` — Staxxy's Settings page tells you if it's missing.

## 🔒 Privacy & safety

| | |
|---|---|
| 🏠 | Backend binds to `127.0.0.1` only — nothing is exposed to the network |
| 🎤 | Wake word + speech-to-text are fully offline (Vosk + faster-whisper) |
| 🔑 | API keys live in Windows Credential Manager, never on disk in plain text |
| 🛡️ | Destructive PC actions require an explicit Approve click — terminal commands always |
| 📜 | Every PC action is logged where you can see it |
| 💾 | Your data is a plain SQLite file on your own disk |

## 🏗️ How it's built

```
┌───────────────────────────────────────────────┐
│  Tauri v2 shell (Rust)                        │
│  system tray · sidecar lifecycle · installer  │
│  ┌─────────────────────────────────────────┐  │
│  │  React 19 + Tailwind v4 (WebView2)      │  │
│  │  chat · dashboard · settings · hexagon  │  │
│  └───────────────┬─────────────────────────┘  │
└──────────────────┼────────────────────────────┘
                   │ HTTP + WebSocket (127.0.0.1:8756)
┌──────────────────▼────────────────────────────┐
│  FastAPI backend (PyInstaller sidecar)        │
│  ├─ Ears: Vosk wake word → Whisper STT       │
│  ├─ Brains: Ollama / Gemini / Claude          │
│  ├─ Memory: SQLite FTS5 + embeddings          │
│  ├─ Tools: tasks · notes · memory · PC ctl    │
│  └─ Voice: edge-tts synthesis                 │
└───────────────────────────────────────────────┘
```

## 🛠️ Building from source

```bash
# backend (Python 3.12+)
cd backend && python -m venv .venv && .venv/Scripts/pip install -r requirements.txt
.venv/Scripts/python run.py

# frontend
cd frontend && npm install && npm run dev

# desktop shell (needs Rust + MSVC Build Tools)
cd desktop && npm install && npx tauri dev

# installer
cd backend && .venv/Scripts/pyinstaller staxxy_backend.spec --noconfirm \
  --distpath "$LOCALAPPDATA/staxxy/pyi-dist" --workpath "$LOCALAPPDATA/staxxy/pyi-build"
cd ../desktop && npx tauri build
```

---

<div align="center"><sub>Built by Spydeyy · guided by the Staxxy Bible 📖</sub></div>
