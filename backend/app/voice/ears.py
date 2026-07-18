"""Staxxy's ears — always-on wake word + local Whisper speech-to-text.

Pipeline (all local, nothing leaves the PC):
- A background thread keeps the mic open (16kHz mono) feeding a small Vosk
  recognizer that only knows a tiny wake grammar ("hey staxxy" etc.).
- On wake: broadcast `wake_word`, then record until silence (RMS-based VAD)
  and transcribe with faster-whisper. The transcript is dispatched as a chat
  turn, so saying "hey staxxy, open spotify" just works.
- Push-to-talk uses the same record+transcribe path via /api/voice/listen.
"""
from __future__ import annotations

import asyncio
import json
import logging
import threading
import time

from ..core.config import MODELS_DIR
from ..core.events import hub
from ..core.settings_store import get_setting

log = logging.getLogger("staxxy.ears")


def _rms(pcm16: bytes) -> float:
    """RMS of 16-bit mono PCM (audioop was removed in Python 3.13)."""
    import numpy as np

    if not pcm16:
        return 0.0
    samples = np.frombuffer(pcm16, dtype=np.int16).astype(np.float64)
    return float(np.sqrt(np.mean(samples * samples)))

SAMPLE_RATE = 16000
BLOCK_SIZE = 4000  # 0.25s blocks
WAKE_PHRASES = ("hey staxxy", "hey stacy", "hey staxi", "wake up staxxy", "staxxy wake up")
# VAD tuning
SILENCE_RMS = 300
MAX_UTTERANCE_S = 12.0
SILENCE_END_S = 1.2
PRE_ROLL_BLOCKS = 2

_VOSK_MODEL_DIR = MODELS_DIR / "vosk-model-small-en-us-0.15"


class Ears:
    def __init__(self) -> None:
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._suspended = threading.Event()  # while speaking/recording elsewhere
        self._whisper = None
        self._whisper_lock = threading.Lock()
        self.available = False
        self.why_unavailable = ""

    # ---------- lifecycle ----------

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop
        if not _VOSK_MODEL_DIR.is_dir():
            self.why_unavailable = f"Wake-word model missing at {_VOSK_MODEL_DIR}"
            log.warning(self.why_unavailable)
            return
        try:
            import sounddevice  # noqa: F401 — probe for a usable input device
            import vosk  # noqa: F401
        except Exception as e:
            self.why_unavailable = f"Audio libraries unavailable: {e}"
            log.warning(self.why_unavailable)
            return
        self._thread = threading.Thread(target=self._run, name="staxxy-ears", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def suspend(self) -> None:
        """Pause wake detection (e.g. while Staxxy speaks, to avoid self-trigger)."""
        self._suspended.set()

    def resume(self) -> None:
        self._suspended.clear()

    # ---------- whisper ----------

    def _get_whisper(self):
        with self._whisper_lock:
            if self._whisper is None:
                from faster_whisper import WhisperModel

                # base.en: good accuracy, ~150MB, CPU int8 runs realtime++
                self._whisper = WhisperModel(
                    "base.en",
                    device="cpu",
                    compute_type="int8",
                    download_root=str(MODELS_DIR / "whisper"),
                )
            return self._whisper

    def transcribe(self, pcm16: bytes) -> str:
        import numpy as np

        audio = np.frombuffer(pcm16, dtype=np.int16).astype(np.float32) / 32768.0
        segments, _info = self._get_whisper().transcribe(
            audio, language="en", vad_filter=True, beam_size=2
        )
        return " ".join(s.text.strip() for s in segments).strip()

    def listen_once(self, max_wait_for_speech: float = 6.0) -> str:
        """Push-to-talk: open a fresh mic stream, wait for speech, record until
        silence, transcribe. Blocking — call via asyncio.to_thread. Raises
        RuntimeError with an honest message when the mic is unusable."""
        import sounddevice as sd

        self.suspend()
        try:
            stream = sd.RawInputStream(
                samplerate=SAMPLE_RATE, blocksize=BLOCK_SIZE, dtype="int16", channels=1
            )
            stream.start()
        except Exception as e:
            self.resume()
            raise RuntimeError(f"No usable microphone: {e}") from e
        try:
            # Wait for voice to start.
            started = time.monotonic()
            pre: list[bytes] = []
            while time.monotonic() - started < max_wait_for_speech:
                block, _ = stream.read(BLOCK_SIZE)
                raw = bytes(block)
                pre.append(raw)
                if len(pre) > PRE_ROLL_BLOCKS:
                    pre.pop(0)
                if _rms(raw) >= SILENCE_RMS:
                    break
            else:
                return ""  # heard nothing
            pcm = self._record_utterance(stream, pre)
            return self.transcribe(pcm)
        finally:
            stream.stop()
            stream.close()
            self.resume()

    # ---------- mic loop ----------

    def _emit(self, event: str, data: dict) -> None:
        if self._loop is None:
            return
        asyncio.run_coroutine_threadsafe(hub.broadcast(event, data), self._loop)

    def _dispatch_chat(self, text: str) -> None:
        """Send a transcribed wake-command into a chat turn."""
        from ..core.db import get_db
        from ..modules import chat  # late import — avoids a cycle at startup

        async def _go() -> None:
            with get_db() as db:
                cur = db.execute("INSERT INTO conversations DEFAULT VALUES")
                conv_id = cur.lastrowid
            await hub.broadcast("conversation_updated", {"id": conv_id, "title": text[:48]})
            # Lets the frontend know this turn was voice-initiated → speak reply.
            await hub.broadcast("wake_chat", {"conversation_id": conv_id, "text": text})
            await chat.run_chat_turn(conv_id, text)

        if self._loop is not None:
            asyncio.run_coroutine_threadsafe(_go(), self._loop)

    def _record_utterance(self, stream, pre_roll: list[bytes]) -> bytes:
        """Record until trailing silence or max length. Returns raw pcm16."""
        chunks: list[bytes] = list(pre_roll)
        started = time.monotonic()
        last_voice = started
        while not self._stop.is_set():
            block, _ = stream.read(BLOCK_SIZE)
            raw = bytes(block)
            chunks.append(raw)
            if _rms(raw) >= SILENCE_RMS:
                last_voice = time.monotonic()
            now = time.monotonic()
            if now - started > MAX_UTTERANCE_S or now - last_voice > SILENCE_END_S:
                break
        return b"".join(chunks)

    def _run(self) -> None:
        import sounddevice as sd
        import vosk

        vosk.SetLogLevel(-1)
        try:
            model = vosk.Model(str(_VOSK_MODEL_DIR))
        except Exception as e:
            self.why_unavailable = f"Could not load wake-word model: {e}"
            log.warning(self.why_unavailable)
            return

        grammar = json.dumps([*WAKE_PHRASES, "[unk]"])
        rec = vosk.KaldiRecognizer(model, SAMPLE_RATE, grammar)

        try:
            stream = sd.RawInputStream(
                samplerate=SAMPLE_RATE, blocksize=BLOCK_SIZE, dtype="int16", channels=1
            )
            stream.start()
        except Exception as e:
            self.why_unavailable = f"No usable microphone: {e}"
            log.warning(self.why_unavailable)
            return

        self.available = True
        log.info("Ears online — listening for 'hey staxxy'")
        ring: list[bytes] = []

        while not self._stop.is_set():
            try:
                block, _ = stream.read(BLOCK_SIZE)
            except Exception:
                time.sleep(0.5)
                continue
            if self._suspended.is_set() or get_setting("wake_word") != "true":
                rec.Reset()
                ring.clear()
                continue
            raw = bytes(block)
            ring.append(raw)
            if len(ring) > PRE_ROLL_BLOCKS:
                ring.pop(0)

            heard = ""
            if rec.AcceptWaveform(raw):
                heard = json.loads(rec.Result()).get("text", "")
            else:
                heard = json.loads(rec.PartialResult()).get("partial", "")
            if not heard:
                continue
            if any(p in heard for p in WAKE_PHRASES):
                rec.Reset()
                log.info("Wake word heard: %r", heard)
                self._emit("wake_word", {"heard": heard})
                self._emit("agent_state", {"state": "listening"})
                pcm = self._record_utterance(stream, list(ring))
                ring.clear()
                self._emit("agent_state", {"state": "thinking"})
                try:
                    text = self.transcribe(pcm)
                except Exception as e:
                    log.warning("Whisper failed: %s", e)
                    self._emit("agent_state", {"state": "idle"})
                    continue
                # Strip a leading wake phrase if Whisper caught it too.
                lowered = text.lower()
                for p in WAKE_PHRASES:
                    if lowered.startswith(p):
                        text = text[len(p):].lstrip(" ,.!?")
                        break
                log.info("Wake command: %r", text)
                if text:
                    self._emit("stt_result", {"text": text, "source": "wake"})
                    self._dispatch_chat(text)
                else:
                    # Woke up but heard nothing — greet and go back to idle.
                    self._emit("stt_result", {"text": "", "source": "wake"})
                    self._emit("agent_state", {"state": "idle"})

        stream.stop()
        stream.close()
        self.available = False


ears = Ears()
