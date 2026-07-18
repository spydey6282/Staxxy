<div align="center">

# ⬡ Staxxy

**Your AI desktop companion — local-first, voice-driven, always there.**

[![Download](https://img.shields.io/badge/⬇_Download-Staxxy_v0.1.0_for_Windows-a855f7?style=for-the-badge)](https://github.com/spydey6282/Staxxy/releases/latest/download/Staxxy_0.1.0_x64-setup.exe)

[All releases](https://github.com/spydey6282/Staxxy/releases) · Windows 10/11 x64 · per-user install, no admin needed

</div>

---

## What she can do

- 💬 **Chat** — streams replies from local AI (Ollama `llama3.1:8b`) or Anthropic cloud, your choice
- 🧠 **Long-term memory** — remembers who you are and what matters between sessions (SQLite + embeddings, on your disk)
- 🎙️ **"Hey Staxxy"** — always-on wake word + Whisper speech-to-text, 100% offline; no audio ever leaves your PC
- 🔊 **Voice replies** — natural TTS with a live audio-reactive hexagon avatar
- 🖥️ **PC control** — open apps and websites, list/close programs, run terminal commands; anything risky pops an approval dialog first (terminal commands *always* ask — that can't be turned off)
- ✅ **Tasks & notes** — tell her in chat, they land in the built-in pages
- 📊 **Dashboard** — morning briefing, stats, recent activity
- 🫥 **System tray** — closing the window keeps her listening; the wake word brings her back up

## Getting started

1. **[Download the installer](https://github.com/spydey6282/Staxxy/releases/latest/download/Staxxy_0.1.0_x64-setup.exe)** and run it.
2. Install [Ollama](https://ollama.com), then pull the models:
   ```
   ollama pull llama3.1:8b
   ollama pull nomic-embed-text
   ```
   *(or skip Ollama and drop an Anthropic API key into Settings — it's stored in Windows Credential Manager, never on disk in plain text)*
3. Launch Staxxy and say **"Hey Staxxy"**.

## Privacy & safety

- Everything runs on `127.0.0.1` — chat, memory, voice models, database are all local
- Wake word (Vosk) and speech-to-text (faster-whisper) are fully offline
- API keys live only in Windows Credential Manager
- Every PC action is logged, and destructive ones require your explicit click

## Tech

| Layer | Stack |
|---|---|
| Desktop shell | Tauri v2 (Rust) — tray, sidecar management |
| Frontend | React 19 · TypeScript · Tailwind v4 · Vite |
| Backend | FastAPI (Python) packaged with PyInstaller, spawned as a sidecar |
| AI | Ollama (local) / Anthropic API · nomic-embed-text embeddings |
| Voice | Vosk wake word · faster-whisper STT · edge-tts |
| Storage | SQLite (WAL, FTS5) |

## Building from source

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
