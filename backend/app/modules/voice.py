"""Voice module — edge-tts synthesis with a small mp3 cache + local STT."""
from __future__ import annotations

import asyncio
import hashlib
import re

import edge_tts
from fastapi import APIRouter
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from ..core.config import TTS_CACHE_DIR
from ..core.settings_store import get_setting
from ..voice.ears import ears, list_input_devices, selected_input_device

router = APIRouter(prefix="/api/voice", tags=["voice"])

# Strip markdown so Staxxy doesn't read out asterisks and backticks.
_MD_PATTERNS = [
    (re.compile(r"```.*?```", re.DOTALL), " code block omitted "),
    (re.compile(r"`([^`]*)`"), r"\1"),
    (re.compile(r"\*\*([^*]*)\*\*"), r"\1"),
    (re.compile(r"\*([^*]*)\*"), r"\1"),
    (re.compile(r"#+ "), ""),
    (re.compile(r"\[([^\]]+)\]\([^)]+\)"), r"\1"),
    (re.compile(r"^[-*+] ", re.MULTILINE), ""),
]

FEMALE_VOICES = [
    "en-US-AriaNeural",
    "en-US-JennyNeural",
    "en-US-AvaNeural",
    "en-US-EmmaNeural",
    "en-GB-SoniaNeural",
    "en-GB-LibbyNeural",
    "en-AU-NatashaNeural",
]


def clean_for_speech(text: str) -> str:
    for pattern, repl in _MD_PATTERNS:
        text = pattern.sub(repl, text)
    return re.sub(r"\s+", " ", text).strip()


class TTSRequest(BaseModel):
    text: str


@router.get("/voices")
async def list_voices() -> dict:
    return {"voices": FEMALE_VOICES, "current": get_setting("tts_voice")}


@router.post("/tts")
async def synthesize(req: TTSRequest):
    text = clean_for_speech(req.text)
    if not text:
        return JSONResponse({"error": "Nothing to speak"}, status_code=400)
    # Speaking very long text is unpleasant; cap it.
    text = text[:2000]

    voice = get_setting("tts_voice") or "en-US-AriaNeural"
    rate = get_setting("tts_rate") or "+8%"
    key = hashlib.sha256(f"{voice}|{rate}|{text}".encode()).hexdigest()[:32]
    out_path = TTS_CACHE_DIR / f"{key}.mp3"

    if not out_path.exists():
        try:
            communicate = edge_tts.Communicate(text, voice, rate=rate)
            await communicate.save(str(out_path))
        except Exception as e:
            return JSONResponse(
                {
                    "error": "TTS failed",
                    "why": str(e),
                    "next_step": "edge-tts needs internet access. Check the connection and try again.",
                },
                status_code=502,
            )

    return FileResponse(out_path, media_type="audio/mpeg")


# ---------- Local speech-to-text (Whisper via the Ears) ----------

@router.get("/status")
def voice_status() -> dict:
    return {
        "ears": ears.available,
        "why": ears.why_unavailable,
        "wake_word": get_setting("wake_word") == "true",
    }


@router.get("/devices")
def audio_devices() -> dict:
    """Input mics visible to the backend; index matches the `input_device` setting."""
    return {
        "inputs": list_input_devices(),
        "selected": selected_input_device(),
    }


@router.post("/listen")
async def listen() -> dict:
    """Push-to-talk: record one utterance from the default mic and transcribe.
    Blocking mic work runs in a thread; returns {"ok", "text"}."""
    try:
        text = await asyncio.to_thread(ears.listen_once)
    except RuntimeError as e:
        return {"ok": False, "error": str(e), "next_step": "Check the Windows microphone."}
    return {"ok": True, "text": text}


class SpeakState(BaseModel):
    speaking: bool


@router.post("/speaking")
def set_speaking(state: SpeakState) -> dict:
    """Frontend tells us when Staxxy's voice is playing. Her ears ignore the
    wake word during playback but keep listening for 'stop staxxy'."""
    if state.speaking:
        ears.speaking_started()
    else:
        ears.speaking_finished()
    return {"ok": True}
