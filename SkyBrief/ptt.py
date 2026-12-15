"""Push-to-talk for the copilot, and listening to your vPilot readbacks.

Copilot button (joystick/yoke): hold, speak a command, release.
  - Set phrases are recognized offline with Vosk (fast, free, no internet).
  - With your AI keys set, anything Vosk can't match goes to the assistant as natural speech.
vPilot button (joystick or keyboard, the same one you use in vPilot): SkyBrief records your
  transmission too, so the ATC listener can check your readback. vPilot still handles the radio.
"""
import io
import logging
import json
import os
import queue
import threading
import time
import wave
import zipfile

import requests

import paths

MODEL_URL = "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"
MODEL_DIR = paths.data("vosk-model-small-en-us-0.15")

VOCAB = """gear up down flaps heading altitude flight level climb descend and maintain to vertical speed minus
negative change flc arm approach nav navigation autopilot on off engage disconnect the autothrottle squawk tune com
standby active decimal point minimums set altimeter standard qnh baro v r rotate one two three four five six seven
eight nine niner zero ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty
forty fifty sixty seventy eighty ninety hundred thousand say again replay repeat last""".split()

status = {"state": "off", "error": "", "device": "", "button": None, "binding": None, "last_heard": "",
          "vp_device": "", "vp_button": None, "vp_key": "", "vp_state": "off"}
settings = {"device": "", "button": None, "mic": None, "vp_device": "", "vp_button": None, "vp_key": ""}
on_text = None       # function(text, wav_bytes, seconds) for the copilot button
on_readback = None   # function(wav_bytes, seconds) for the vPilot button


def _ensure_model():
    if os.path.isdir(MODEL_DIR):
        return MODEL_DIR
    status["note"] = "Downloading the offline speech model (40 MB, one time). Buttons already work."
    r = requests.get(MODEL_URL, timeout=600)
    r.raise_for_status()
    zipfile.ZipFile(io.BytesIO(r.content)).extractall(paths.DATA)
    status["note"] = ""
    return MODEL_DIR


def list_devices():
    try:
        import pygame
        pygame.init()
        pygame.joystick.init()
        return [pygame.joystick.Joystick(i).get_name() for i in range(pygame.joystick.get_count())]
    except Exception:
        return []


def list_mics():
    try:
        import sounddevice as sd
        return [{"id": i, "name": d["name"]} for i, d in enumerate(sd.query_devices()) if d["max_input_channels"] > 0]
    except Exception:
        return []


def start_binding(which="copilot"):
    """The next button (or, for vPilot, key) you press becomes that push-to-talk."""
    status["binding"] = which


def to_wav(pcm16, rate=16000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm16)
    return buf.getvalue()


class _Recorder:
    def __init__(self):
        self.q = queue.Queue()
        self.stream = None
        self.t0 = 0

    def start(self, mic):
        import sounddevice as sd
        self.q = queue.Queue()
        self.t0 = time.time()
        self.stream = sd.RawInputStream(samplerate=16000, blocksize=4000, dtype="int16", channels=1,
                                        device=mic, callback=lambda data, *_: self.q.put(bytes(data)))
        self.stream.start()

    def stop(self):
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None
        chunks = []
        while not self.q.empty():
            chunks.append(self.q.get())
        return b"".join(chunks), time.time() - self.t0


def _recognize(model, audio):
    from vosk import KaldiRecognizer
    rec = KaldiRecognizer(model, 16000, json.dumps(VOCAB + ["[unk]"]))
    rec.AcceptWaveform(audio)
    return json.loads(rec.FinalResult()).get("text", "").replace("[unk]", "").strip()


class _Vp:
    """vPilot push-to-talk: records your readback while you transmit."""
    def __init__(self):
        self.rec = _Recorder()
        self.held = False

    def down(self):
        if self.held:
            return
        self.held = True
        status["vp_state"] = "recording"
        try:
            self.rec.start(settings["mic"])
        except Exception as e:
            status["error"] = f"Microphone: {e}"
            self.held = False

    def up(self):
        if not self.held:
            return
        self.held = False
        audio, secs = self.rec.stop()
        status["vp_state"] = "ready"
        if on_readback and secs > 0.6:
            threading.Thread(target=on_readback, args=(to_wav(audio), secs), daemon=True).start()


_vp = _Vp()


def _keyboard_hook():
    """Optional: a keyboard key as the vPilot push-to-talk."""
    try:
        import keyboard
    except ImportError:
        return

    def on_event(e):
        name = (e.name or "").lower()
        if status["binding"] == "vpilot" and e.event_type == "down":
            settings.update(vp_key=name, vp_device="", vp_button=None)
            status.update(binding=None, vp_key=name, vp_device="", vp_button=None)
            return
        if settings["vp_key"] and name == settings["vp_key"]:
            (_vp.down if e.event_type == "down" else _vp.up)()
    keyboard.hook(on_event)


def _speech_engine():
    """Offline Vosk if it's installed; otherwise Whisper (free on this PC, or your OpenAI key)."""
    try:
        from vosk import Model, SetLogLevel
        SetLogLevel(-1)
        return ("vosk", Model(_ensure_model()))
    except ImportError:
        pass
    except Exception as e:
        status["error"] = f"Couldn't load the offline speech model ({e}); using the other speech recognition instead."
    return ("ai", None)


def _hear(engine, audio):
    kind, model = engine
    if kind == "vosk":
        return _recognize(model, audio)
    import ai
    try:
        return ai.transcribe(to_wav(audio), len(audio) / 32000, prompt="Pilot commands like: gear down, flaps fifteen, heading two seven zero, climb and maintain one one thousand, "
                             "squawk four five two one, tune com one standby one two four point three five, autopilot on.").strip()
    except Exception as e:
        status["error"] = f"Speech recognition: {e}"
        return ""


def _loop():
    # SDL only reports joystick buttons to the app in front unless told otherwise, and MSFS is in front.
    os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    try:
        import pygame
    except ImportError:
        status.update(state="off", vp_state="off", error="Joystick buttons need the pygame-ce package. Run start.bat again.")
        return
    # Buttons start working right away; the offline speech model (40 MB the first time) loads in the background.
    engine = ["ai", None]

    def load_speech():
        kind, model = _speech_engine()
        engine[0], engine[1] = kind, model
        if status["state"] == "downloading speech model":
            status["state"] = "ready"
    threading.Thread(target=load_speech, daemon=True).start()
    try:
        import sounddevice  # noqa: F401
    except Exception:
        status["error"] = "Microphone package missing, so voice commands are off (buttons still work). Run start.bat again."
    pygame.init()
    pygame.joystick.init()
    threading.Thread(target=_keyboard_hook, daemon=True).start()
    sticks, rec, held = {}, _Recorder(), False
    logging.info("Push-to-talk ready; %d controller(s) connected", pygame.joystick.get_count())
    status.update(state="ready", vp_state="ready", error="")
    while True:
        for i in range(pygame.joystick.get_count()):
            if i not in sticks:
                j = pygame.joystick.Joystick(i)
                j.init()
                sticks[i] = j
                logging.info("Controller found: %s (%d buttons)", j.get_name(), j.get_numbuttons() if hasattr(j, "get_numbuttons") else -1)
        for ev in pygame.event.get():
            if ev.type not in (pygame.JOYBUTTONDOWN, pygame.JOYBUTTONUP):
                continue
            name = sticks[ev.joy].get_name() if ev.joy in sticks else ""
            if status["binding"] and ev.type == pygame.JOYBUTTONDOWN:
                if status["binding"] == "vpilot":
                    settings.update(vp_device=name, vp_button=ev.button, vp_key="")
                    status.update(vp_device=name, vp_button=ev.button, vp_key="")
                else:
                    settings.update(device=name, button=ev.button)
                    status.update(device=name, button=ev.button)
                status["binding"] = None
                continue
            if name == settings["vp_device"] and ev.button == settings["vp_button"]:
                (_vp.down if ev.type == pygame.JOYBUTTONDOWN else _vp.up)()
                continue
            if name != settings["device"] or ev.button != settings["button"]:
                continue
            if ev.type == pygame.JOYBUTTONDOWN and not held:
                held = True
                status["state"] = "listening"
                try:
                    rec.start(settings["mic"])
                except Exception as e:
                    status["error"] = f"Microphone: {e}"
                    held = False
            elif ev.type == pygame.JOYBUTTONUP and held:
                held = False
                status["state"] = "thinking"
                audio, secs = rec.stop()
                text = _hear(engine, audio) if secs > 0.3 else ""
                status.update(state="ready", last_heard=text)
                if on_text and secs > 0.3:
                    threading.Thread(target=on_text, args=(text, to_wav(audio), secs), daemon=True).start()
        time.sleep(0.02)


def start():
    status.update(device=settings["device"], button=settings["button"], vp_device=settings["vp_device"],
                  vp_button=settings["vp_button"], vp_key=settings["vp_key"])
    threading.Thread(target=_loop, daemon=True).start()
