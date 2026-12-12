"""Free speech recognition on your own PC (Whisper, via faster-whisper). No API key, no cost.

The model (about 140 MB) downloads once into SkyBrief's data folder, in the background, the first time
SkyBrief starts with this package installed. Until it's ready, SkyBrief uses an OpenAI key if you set one.
"""
import io
import logging
import os
import threading
import wave

import paths

MODEL = "base.en"          # good on radio English, about 1 second per call on a normal CPU
_state = {"model": None, "loading": False, "error": ""}
_lock = threading.Lock()


def installed():
    try:
        import faster_whisper  # noqa: F401
        return True
    except Exception:
        return False


def ready():
    return _state["model"] is not None


def status():
    if ready():
        return "ready"
    if _state["loading"]:
        return "downloading"
    return "error" if _state["error"] else ("not installed" if not installed() else "idle")


def load_in_background():
    """Start loading (and, the first time, downloading) the model without blocking anything."""
    if ready() or _state["loading"] or not installed():
        return
    _state["loading"] = True

    def run():
        try:
            from faster_whisper import WhisperModel
            root = os.path.join(paths.DATA, "whisper")
            os.makedirs(root, exist_ok=True)
            m = WhisperModel(MODEL, device="cpu", compute_type="int8", download_root=root)
            _state.update(model=m, error="")
            logging.info("Offline speech recognition ready (%s)", MODEL)
        except Exception as e:
            _state["error"] = str(e)
            logging.warning("Offline speech recognition couldn't load", exc_info=True)
        finally:
            _state["loading"] = False
    threading.Thread(target=run, daemon=True).start()


def transcribe(wav_bytes, prompt=""):
    """WAV bytes -> text. Raises if the model isn't ready."""
    if not ready():
        raise RuntimeError("Offline speech recognition isn't ready yet.")
    import numpy as np
    with wave.open(io.BytesIO(wav_bytes)) as w:
        rate, ch = w.getframerate(), w.getnchannels()
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    audio = pcm.astype(np.float32) / 32768.0
    if ch > 1:
        audio = audio.reshape(-1, ch).mean(axis=1)
    if rate != 16000 and len(audio):
        n = int(len(audio) * 16000 / rate)
        audio = np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio).astype(np.float32)
    with _lock:   # one at a time; the model isn't meant to be shared across threads
        segs, _ = _state["model"].transcribe(audio, language="en", beam_size=1, vad_filter=False,
                                             initial_prompt=prompt[:400] or None, condition_on_previous_text=False)
        return " ".join(s.text.strip() for s in segs).strip()
