"""The copilot's voice: a speech queue with its own volume and voice choice.

On Windows it uses the built-in voices (SAPI, through pyttsx3), so it plays
from SkyBrief, not through the sim. The natural voice uses your own OpenAI key.
Every spoken line is also kept in a log the screens can show.
"""
import queue
import threading
import time

_q = queue.Queue()
log = []            # [{"time", "text", "kind"}], newest last
settings = {"voice": "", "volume": 80, "enabled": True, "natural": False, "natural_voice": "onyx"}
speaking = {"now": False, "until": 0.0}   # the ATC listener ignores audio while the copilot talks
NATURAL_VOICES = [{"id": "onyx", "name": "Onyx (deep male)"}, {"id": "echo", "name": "Echo (male)"},
                  {"id": "fable", "name": "Fable (British male)"}, {"id": "alloy", "name": "Alloy (neutral)"},
                  {"id": "nova", "name": "Nova (female)"}, {"id": "shimmer", "name": "Shimmer (female)"}]
_engine_ok = {"ok": None, "error": ""}
on_warning = []  # functions called with the text of each Safety Watch warning (the logbook uses this)


def voices():
    try:
        import pyttsx3
        eng = pyttsx3.init()
        out = [{"id": v.id, "name": v.name} for v in eng.getProperty("voices")]
        eng.stop()
        return out
    except Exception:
        return []


def say(text, kind="callout", priority=False):
    """Queue a line. Safety warnings jump the queue."""
    item = {"time": time.strftime("%H:%M:%S"), "text": text, "kind": kind}
    log.append(item)
    del log[:-200]
    if kind == "warning":
        for fn in on_warning:
            try:
                fn(text)
            except Exception:
                pass
    if settings["enabled"]:
        if priority:
            with _q.mutex:
                _q.queue.appendleft(text)
                _q.not_empty.notify()
        else:
            _q.put(text)
    return item


def _play_natural(text):
    """The natural voice (your OpenAI key): fetched as MP3 and played with pygame. Returns False to fall back."""
    try:
        import ai
        if not settings["natural"] or not ai.ready()["voice"]:
            return False
        import io
        import pygame
        mp3 = ai.speak(text, settings["natural_voice"])
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        snd = pygame.mixer.Sound(io.BytesIO(mp3))
        snd.set_volume(max(0, min(100, settings["volume"])) / 100)
        ch = snd.play()
        while ch.get_busy():
            time.sleep(0.05)
        return True
    except Exception as e:
        _engine_ok["error"] = f"Natural voice unavailable ({e}); using the Windows voice."
        return False


def _worker():
    try:
        import pyttsx3
    except ImportError:
        pyttsx3 = None
        _engine_ok.update(ok=False, error="pyttsx3 not installed, so callouts show on screen only")
    if pyttsx3:
        _engine_ok["ok"] = True
    while True:
        text = _q.get()
        speaking["now"] = True
        try:
            if _play_natural(text) or not pyttsx3:
                continue
            eng = pyttsx3.init()
            if settings["voice"]:
                eng.setProperty("voice", settings["voice"])
            eng.setProperty("volume", max(0, min(100, settings["volume"])) / 100)
            eng.setProperty("rate", 185)
            eng.say(text)
            eng.runAndWait()
            eng.stop()
        except Exception as e:
            _engine_ok.update(ok=False, error=str(e))
        finally:
            speaking["now"] = False
            speaking["until"] = time.time() + 0.6


def start():
    threading.Thread(target=_worker, daemon=True).start()


def status():
    return {"ok": _engine_ok["ok"], "error": _engine_ok["error"], "settings": settings}
