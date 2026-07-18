"""Staxxy backend configuration."""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Backend root: staxxy/backend/
BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent

_FROZEN = bool(getattr(sys, "frozen", False))  # running as a PyInstaller exe
_LOCALAPPDATA = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))

# Data: dev keeps it next to the source (gitignored); the packaged exe uses
# %LOCALAPPDATA%/staxxy/data — its own extraction dir is temp and wiped.
_DEFAULT_DATA = _LOCALAPPDATA / "staxxy/data" if _FROZEN else BACKEND_DIR / "data"
DATA_DIR = Path(os.environ.get("STAXXY_DATA_DIR", _DEFAULT_DATA))
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "staxxy.db"
TTS_CACHE_DIR = DATA_DIR / "tts-cache"
TTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)

# Speech models (vosk wake word, whisper STT) — outside OneDrive, shared
# between dev and the packaged exe.
MODELS_DIR = Path(os.environ.get("STAXXY_MODELS_DIR", _LOCALAPPDATA / "staxxy/models"))
MODELS_DIR.mkdir(parents=True, exist_ok=True)

HOST = "127.0.0.1"
PORT = 8756

OLLAMA_URL = os.environ.get("STAXXY_OLLAMA_URL", "http://127.0.0.1:11434")

# Defaults — all overridable from the Settings page (stored in DB).
DEFAULTS: dict[str, str] = {
    "user_name": "Spydeyy",
    "provider": "ollama",
    "chat_model": "llama3.1:8b",
    "embed_model": "nomic-embed-text",
    "tts_voice": "en-US-AriaNeural",
    "tts_rate": "+8%",
    "auto_speak": "true",
    "break_reminders": "false",
    "break_interval_min": "50",
    "pc_confirm_risky": "true",
    "wake_word": "true",
    # Audio devices: "" = system default. Input is a sounddevice index (str);
    # output is handled by the frontend (browser sinkId), stored for the UI.
    "input_device": "",
    "output_device": "",
    # Last model used per provider — switching brains restores your choice.
    "model_ollama": "llama3.1:8b",
    "model_gemini": "gemini-2.5-flash",
    "model_anthropic": "claude-opus-4-8",
}

KEYRING_SERVICE = "staxxy"
