"""Staxxy's ears — always-on wake word + local Whisper speech-to-text.

Pipeline (all local, nothing leaves the PC):
- A background thread keeps the mic open (16kHz mono) feeding a small Vosk
  recognizer that only knows a tiny wake grammar ("hey staxxy" etc.).
- On wake: broadcast `wake_word`, then record until silence (RMS-based VAD)
  and transcribe with faster-whisper. The transcript is dispatched as a chat
  turn, so saying "hey staxxy, open spotify" just works.
- Bare "hey staxxy" with no command: Staxxy answers ("Yes? What do you
  need?") via the frontend TTS, then listens again for the follow-up.
- Push-to-talk uses the same record+transcribe path via /api/voice/listen.
- The mic is chosen by the `input_device` setting (sounddevice index; empty
  = system default) and hot-swaps when the setting changes.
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
# Heard while Staxxy is speaking → cut her off immediately. All contain her
# name so her own voice through the speakers can't accidentally match.
STOP_PHRASES = ("stop staxxy", "staxxy stop", "stop stacy", "stacy stop", "staxxy shut up")
# VAD tuning
SILENCE_RMS = 300
MAX_UTTERANCE_S = 300.0  # hard safety cap — speech really ends on silence
SILENCE_END_S = 2.0  # natural-pause tolerance; only reply once you're done
PRE_ROLL_BLOCKS = 2
FOLLOWUP_WAIT_S = 20.0  # after "What do you need?" — then back to idle

_VOSK_MODEL_DIR = MODELS_DIR / "vosk-model-small-en-us-0.15"


def selected_input_device() -> int | None:
    """The configured mic as a sounddevice index, or None for system default."""
    raw = (get_setting("input_device") or "").strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def list_input_devices() -> list[dict]:
    """Enumerate input-capable devices, one entry per physical mic.

    Windows exposes every mic through several host APIs (MME, DirectSound,
    WASAPI...); we list only the default host API's view so each mic shows up
    once, with the index sounddevice expects.
    """
    import sounddevice as sd

    devices = []
    try:
        default_in = sd.default.device[0]
        hostapis = sd.query_hostapis()
        default_api = sd.query_devices(default_in)["hostapi"] if default_in >= 0 else 0
        for idx, dev in enumerate(sd.query_devices()):
            if dev["max_input_channels"] <= 0 or dev["hostapi"] != default_api:
                continue
            if "sound mapper" in dev["name"].lower():
                continue  # meta-device — same as "system default"
            devices.append(
                {
                    "index": idx,
                    "name": dev["name"],
                    "default": idx == default_in,
                    "hostapi": hostapis[dev["hostapi"]]["name"],
                }
            )
    except Exception as e:
        log.warning("Device enumeration failed: %s", e)
    return devices


class Ears:
    def __init__(self) -> None:
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._suspended = threading.Event()  # while speaking/recording elsewhere
        self._speaking = threading.Event()  # TTS is playing → watch for "stop staxxy"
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

    def speaking_started(self) -> None:
        """TTS began: ignore the wake word but listen for 'stop staxxy'."""
        self._speaking.set()
        self._suspended.set()

    def speaking_finished(self) -> None:
        self._speaking.clear()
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
        """Push-to-talk: open a fresh stream on the chosen mic, wait for speech,
        record until silence, transcribe. Blocking — call via asyncio.to_thread.
        Raises RuntimeError with an honest message when the mic is unusable."""
        import sounddevice as sd

        self.suspend()
        try:
            stream = sd.RawInputStream(
                samplerate=SAMPLE_RATE,
                blocksize=BLOCK_SIZE,
                dtype="int16",
                channels=1,
                device=selected_input_device(),
            )
            stream.start()
        except Exception as e:
            self.resume()
            raise RuntimeError(f"No usable microphone: {e}") from e
        try:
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

    def _greet_and_listen(self, stream) -> str:
        """Bare wake word: say the greeting via the frontend, then listen for a
        follow-up command on the already-open stream. Returns the transcript."""
        name = get_setting("user_name") or ""
        greeting = f"Yes, {name}? What do you need?" if name else "Yes? What do you need?"
        self._emit("wake_greeting", {"text": greeting})

        # The frontend suspends us while the greeting plays; wait for that
        # cycle (start → finish), with timeouts in case no client is around.
        deadline = time.monotonic() + 4.0
        while time.monotonic() < deadline and not self._suspended.is_set():
            if self._stop.is_set():
                return ""
            time.sleep(0.05)
        deadline = time.monotonic() + 12.0
        while time.monotonic() < deadline and self._suspended.is_set():
            if self._stop.is_set():
                return ""
            time.sleep(0.05)

        # Drop audio buffered while we waited (contains the greeting itself).
        try:
            backlog = stream.read_available
            if backlog:
                stream.read(backlog)
        except Exception:
            pass

        self._emit("agent_state", {"state": "listening"})
        started = time.monotonic()
        pre: list[bytes] = []
        while time.monotonic() - started < FOLLOWUP_WAIT_S and not self._stop.is_set():
            block, _ = stream.read(BLOCK_SIZE)
            raw = bytes(block)
            pre.append(raw)
            if len(pre) > PRE_ROLL_BLOCKS:
                pre.pop(0)
            if _rms(raw) >= SILENCE_RMS:
                pcm = self._record_utterance(stream, pre)
                self._emit("agent_state", {"state": "thinking"})
                try:
                    return self.transcribe(pcm)
                except Exception as e:
                    log.warning("Whisper failed on follow-up: %s", e)
                    return ""
        return ""  # stayed silent — go back to sleep quietly

    def _handle_wake(self, stream, ring: list[bytes]) -> None:
        """Wake word detected: capture the command (or greet + retry once)."""
        self._emit("wake_word", {})
        self._emit("agent_state", {"state": "listening"})
        pcm = self._record_utterance(stream, list(ring))

        # The pre-roll holds the tail of "hey staxxy" (always voiced), so look
        # past it: no voiced audio after the wake phrase = a bare "hey staxxy".
        # Skipping Whisper here also avoids its silence hallucinations ("you",
        # "thank you") turning into phantom chat commands.
        offset = PRE_ROLL_BLOCKS * BLOCK_SIZE * 2  # int16 mono = 2 bytes/frame
        step = BLOCK_SIZE * 2
        voiced = any(
            _rms(pcm[i : i + step]) >= SILENCE_RMS for i in range(offset, len(pcm), step)
        )

        text = ""
        if voiced:
            self._emit("agent_state", {"state": "thinking"})
            try:
                text = self.transcribe(pcm)
            except Exception as e:
                log.warning("Whisper failed: %s", e)
                self._emit("agent_state", {"state": "idle"})
                return
            # Strip a leading wake phrase if Whisper caught it too.
            lowered = text.lower()
            for p in WAKE_PHRASES:
                if lowered.startswith(p):
                    text = text[len(p):].lstrip(" ,.!?")
                    break
        if not text:
            # Just "hey staxxy" — answer and listen for the actual command.
            text = self._greet_and_listen(stream)
        log.info("Wake command: %r", text)
        if text:
            self._emit("stt_result", {"text": text, "source": "wake"})
            self._dispatch_chat(text)
        else:
            self._emit("agent_state", {"state": "idle"})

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

        grammar = json.dumps([*WAKE_PHRASES, *STOP_PHRASES, "[unk]"])
        rec = vosk.KaldiRecognizer(model, SAMPLE_RATE, grammar)

        last_error = ""
        while not self._stop.is_set():
            device = selected_input_device()
            try:
                stream = sd.RawInputStream(
                    samplerate=SAMPLE_RATE,
                    blocksize=BLOCK_SIZE,
                    dtype="int16",
                    channels=1,
                    device=device,
                )
                stream.start()
            except Exception as e:
                msg = f"Microphone unusable (device={device if device is not None else 'default'}): {e}"
                if msg != last_error:
                    log.warning(msg)
                    last_error = msg
                self.available = False
                self.why_unavailable = msg
                # Wait, then retry — the mic may appear or the setting change.
                for _ in range(30):
                    if self._stop.is_set():
                        return
                    if selected_input_device() != device:
                        break
                    time.sleep(0.1)
                continue

            self.available = True
            self.why_unavailable = ""
            last_error = ""
            log.info(
                "Ears online — listening for 'hey staxxy' (device=%s)",
                device if device is not None else "default",
            )
            ring: list[bytes] = []

            while not self._stop.is_set():
                if selected_input_device() != device:
                    log.info("Input device changed — reopening mic")
                    break  # outer loop reopens with the new device
                try:
                    block, _ = stream.read(BLOCK_SIZE)
                except Exception:
                    time.sleep(0.5)
                    continue
                speaking = self._speaking.is_set()
                if (self._suspended.is_set() and not speaking) or get_setting(
                    "wake_word"
                ) != "true":
                    # Suspended for recording elsewhere (or disabled): drop audio.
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
                if speaking:
                    # Staxxy is talking — only "stop staxxy" matters here.
                    if any(p in heard for p in STOP_PHRASES):
                        rec.Reset()
                        ring.clear()
                        log.info("Stop command heard: %r", heard)
                        self._emit("stop_speaking", {})
                    continue
                if any(p in heard for p in WAKE_PHRASES):
                    rec.Reset()
                    log.info("Wake word heard: %r", heard)
                    self._handle_wake(stream, ring)
                    ring.clear()

            stream.stop()
            stream.close()
            self.available = False


ears = Ears()
