"""Voice module — edge-tts synthesis with a small mp3 cache."""
from __future__ import annotations

import hashlib
import re

import edge_tts
from fastapi import APIRouter
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from ..core.config import TTS_CACHE_DIR
from ..core.settings_store import get_setting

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
