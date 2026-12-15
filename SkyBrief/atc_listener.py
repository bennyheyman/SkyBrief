"""ATC listener (your own AI keys): hears calls to your callsign, checks your readback, then sets the instruments.

How it works
1. Captures what your headset plays (Windows WASAPI loopback), which includes vPilot's radio.
2. Finds speech (WebRTC voice detection) and skips anything said while the copilot is talking.
3. Transcribes each transmission (free Whisper on your PC, or OpenAI), keeps only calls that
   sound like your callsign, and pulls out the instructions (Claude).
4. When you read back on vPilot, compares your readback with the instruction. If it matches,
   sets the squawk, altitude, heading, speed and next frequency (COM1 standby). Mismatches are
   highlighted on screen.
"""
import json
import queue
import re
import threading
import time

import ai
import commands
import sim
import voice

log = []          # calls to you and your readbacks, newest last
pending = {}      # the last instruction waiting for your readback
status = {"state": "off", "error": "", "device": ""}
settings = {"enabled": False, "device": None, "autofill": True, "record": True}
recordings = []   # radio playback: every transmission heard on frequency and yours, newest last
KEEP_SECONDS = 30 * 60
KEEP_BYTES = 40 * 1024 * 1024
_rec_lock = threading.Lock()
_rec_next = [1]
ctx = {"callsign": "", "telephony": "", "fixes": []}
_segments = queue.Queue()

PHON = {"alfa": "a", "alpha": "a", "bravo": "b", "charlie": "c", "delta": "d", "echo": "e", "foxtrot": "f", "golf": "g",
        "hotel": "h", "india": "i", "juliet": "j", "juliett": "j", "kilo": "k", "lima": "l", "mike": "m", "november": "n",
        "oscar": "o", "papa": "p", "quebec": "q", "romeo": "r", "sierra": "s", "tango": "t", "uniform": "u", "victor": "v",
        "whiskey": "w", "xray": "x", "x-ray": "x", "yankee": "y", "zulu": "z"}
AIRLINES = {"AAL": "american", "DAL": "delta", "UAL": "united", "SWA": "southwest", "JBU": "jetblue", "ASA": "alaska",
            "NKS": "spirit", "FFT": "frontier", "SKW": "skywest", "ENY": "envoy", "RPA": "brickyard", "FDX": "fedex",
            "UPS": "ups", "BAW": "speedbird", "VIR": "virgin", "DLH": "lufthansa", "AFR": "airfrans", "KLM": "klm",
            "EZY": "easy", "RYR": "ryanair", "ACA": "air canada", "WJA": "westjet", "QFA": "qantas", "UAE": "emirates",
            "QTR": "qatari", "EJA": "execjet", "LXJ": "flexjet", "XOJ": "exojet", "JTL": "jet linx"}


# --- callsign matching -------------------------------------------------------------------
_ONES = {"zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
         "eight": "8", "nine": "9", "niner": "9", "ten": "10", "eleven": "11", "twelve": "12", "thirteen": "13", "fourteen": "14",
         "fifteen": "15", "sixteen": "16", "seventeen": "17", "eighteen": "18", "nineteen": "19"}
_TENS = {"twenty": 2, "thirty": 3, "forty": 4, "fifty": 5, "sixty": 6, "seventy": 7, "eighty": 8, "ninety": 9}


def _tokens(text):
    """Radio words -> tokens, each a set of ways to spell it.
    Numbers are kept the way ATC groups them ("twelve thirty four" -> 12, 34), so 'Southwest twelve thirty four'
    and 'Southwest one two three four' both read as southwest1234. Phonetic words keep both spellings, so 'delta'
    is the letter d and the airline Delta."""
    t = re.sub(r"x[\s-]ray", "xray", text.lower())
    words = re.findall(r"[a-z]+|\d+|[,.;:!?]", t.replace("-", " "))
    out, i = [], 0
    while i < len(words):
        w = words[i]
        if w in _TENS:
            nxt = words[i + 1] if i + 1 < len(words) else ""
            if nxt in _ONES and len(_ONES[nxt]) == 1 and nxt not in ("zero", "oh"):
                out.append({str(_TENS[w]) + _ONES[nxt]}); i += 2; continue
            out.append({str(_TENS[w] * 10)})
        elif w in _ONES:
            out.append({_ONES[w]})
        elif w == "hundred":
            out.append({"00"})
        elif w == "thousand":
            out.append({"000"})
        elif w in ",.;:!?":
            out.append({"|"})       # a pause: numbers either side are separate
        elif w in PHON:
            out.append({PHON[w], w})
        else:
            out.append({w})
        i += 1
    return out


def _isnum(tok):
    return all(x.isdigit() for x in tok)


def _matches(tokens, variant):
    """Is variant spelled by whole consecutive tokens, without running into more digits either side?"""
    n = len(tokens)

    def walk(k, pos):
        if pos == len(variant):
            return not (variant[-1].isdigit() and k < n and _isnum(tokens[k]))
        if k >= n:
            return False
        return any(variant.startswith(alt, pos) and walk(k + 1, pos + len(alt)) for alt in tokens[k] if alt)
    for i in range(n):
        if variant[0].isdigit() and i > 0 and _isnum(tokens[i - 1]):
            continue
        if walk(i, 0):
            return True
    return False


def _compact(text):
    """Old helper, still used for display/debug: the transcript squashed together."""
    return "".join(sorted(t)[0] for t in _tokens(text))


def callsign_variants(cs):
    cs = (cs or "").upper()
    out = {cs.lower()}
    m = re.match(r"^([A-Z]{3})(\d+[A-Z]*)$", cs)
    if m:                              # airline callsign: SWA1234 -> "southwest1234"
        if m.group(1) in AIRLINES:
            out.add(re.sub(r"[^a-z0-9]", "", AIRLINES[m.group(1)]) + m.group(2).lower())
        else:                          # telephony unknown: match the flight number; the AI double-checks
            out.add(m.group(2).lower())
        return {v for v in out if len(v) >= 3}
    if re.match(r"^N\d", cs):          # US tail: N601GX, often shortened to "1GX" or "601GX"
        out.add(cs[1:].lower())
        out.add(cs[-3:].lower())
    elif len(cs) >= 5 and cs[:2].isalpha():   # other registrations: G-ABCD -> "BCD"
        out.add(cs[-3:].lower())
    return {re.sub(r"[^a-z0-9]", "", v) for v in out if len(v) >= 3}


def addressed_to_us(text, cs):
    toks = _tokens(text)
    return any(_matches(toks, v) for v in callsign_variants(cs))


# --- instruction parsing --------------------------------------------------------------------
PARSE_SYSTEM = """You read VATSIM radio transcripts for one aircraft. Decide if the call is addressed to that aircraft and pull out the instructions.
Reply with JSON only:
{"to_us": true|false, "station": "<who is talking, if said>", "items": {"altitude_ft": n, "flight_level": n, "heading": n,
"speed_kt": n, "squawk": "nnnn", "frequency": "nnn.nnn", "next_station": "", "runway": "", "clearance_limit": "",
"route": "", "direct_to": "", "approach": "", "taxi": ""}, "readback": ["<item keys that need reading back>"], "summary": "<one short line>"}
Leave out items that weren't said. Transcripts can have errors; use the callsign and context to fix obvious ones.
Never invent numbers."""


def parse_instruction(text):
    msg = f"Our callsign: {ctx['callsign']} (spoken {ctx['telephony'] or ctx['callsign']}). Nearby fixes: {', '.join(ctx['fixes'][:30])}.\nTranscript: {text}"
    raw = ai.chat(PARSE_SYSTEM, [{"role": "user", "content": msg}], max_tokens=300)
    m = re.search(r"\{.*\}", raw, re.S)
    return json.loads(m.group(0)) if m else {"to_us": False}


# --- readback check -----------------------------------------------------------------------------
def _digits(s):
    return re.sub(r"\D", "", str(s))


def check_readback(items, keys, readback_text):
    """Which read-back items match? Returns {key: True/False}."""
    rb = commands.normalize(readback_text.lower().replace("-", " "))
    rb_digits = re.sub(r"[^0-9]", "", rb)
    rb_words = set(re.findall(r"[a-z0-9]+", rb))
    out = {}
    for k in keys or []:
        v = items.get(k)
        if v in (None, ""):
            continue
        if k == "altitude_ft":
            ft = int(float(v))
            out[k] = _digits(ft) in rb_digits or (ft % 100 == 0 and bool(re.search(rf"\b(?:flight level|fl) ?0?{ft // 100}\b", rb)))
        elif k == "flight_level":
            fl = int(float(v))
            out[k] = bool(re.search(rf"\b(?:flight level|fl) ?0?{fl}\b", rb)) or str(fl * 100) in rb_digits or str(fl) in rb_digits
        elif k in ("heading", "speed_kt", "squawk"):
            out[k] = _digits(v) in rb_digits or _digits(v).lstrip("0") in re.findall(r"\d+", rb)
        elif k == "frequency":
            d = _digits(v).rstrip("0")
            out[k] = d[:5] in rb_digits
        elif k == "runway":
            m = re.fullmatch(r"0?(\d{1,2})\s*([LRC])?", str(v).strip().upper())
            if not m:
                out[k] = _digits(v) in rb_digits
                continue
            num, side = int(m.group(1)), m.group(2) or ""
            sides = {"L": ("l", "left"), "R": ("r", "right"), "C": ("c", "center", "centre")}.get(side, ())
            ok = False
            for mm in re.finditer(r"\b(\d{1,2})\s*(left|right|center|centre|l|r|c)?\b", rb):
                if int(mm.group(1)) == num and (not side or (mm.group(2) or "") in sides):
                    ok = True
            out[k] = ok
        else:
            words = [w for w in re.findall(r"[a-z0-9]+", commands.normalize(str(v).lower())) if len(w) > 2]
            out[k] = not words or sum(w in rb_words for w in words) / len(words) >= 0.5
    return out


def autofill(items):
    done = []
    if items.get("squawk") and re.fullmatch(r"[0-7]{4}", str(items["squawk"])):
        sim.send("XPNDR_SET", int(str(items["squawk"]), 16)); done.append(f"squawk {items['squawk']}")
    alt = items.get("altitude_ft") or (int(items["flight_level"]) * 100 if items.get("flight_level") else None)
    if alt:
        sim.send("AP_ALT_VAR_SET_ENGLISH", int(alt)); done.append(f"altitude {int(alt):,}")
    if items.get("heading") is not None:
        sim.send("HEADING_BUG_SET", int(items["heading"]) % 360); done.append(f"heading {int(items['heading']):03d}")
    if items.get("speed_kt"):
        sim.send("AP_SPD_VAR_SET", int(items["speed_kt"])); done.append(f"speed {items['speed_kt']}")
    if items.get("frequency"):
        try:
            hz = int(round(float(items["frequency"]) * 1_000_000))
            if 118_000_000 <= hz <= 137_000_000:
                sim.send("COM_STBY_RADIO_SET_HZ", hz); done.append(f"{items['frequency']} in COM1 standby")
        except ValueError:
            pass
    return done


def _add(entry):
    entry["time"] = time.strftime("%H:%M:%S")
    log.append(entry)
    del log[:-100]
    return entry


# --- radio playback -----------------------------------------------------------------------------
def record(wav, seconds, kind="radio"):
    """Keep a transmission for playback. kind: "radio" (heard on frequency) or "you" (your own transmission)."""
    rec = {"id": 0, "ts": time.time(), "time": time.strftime("%H:%M:%S"), "seconds": round(float(seconds), 1),
           "kind": kind, "text": "", "to_us": False, "station": "", "wav": wav}
    with _rec_lock:
        rec["id"] = _rec_next[0]
        _rec_next[0] += 1
        recordings.append(rec)
        _trim()
    return rec


def _trim():
    cutoff = time.time() - KEEP_SECONDS
    while recordings and (recordings[0]["ts"] < cutoff or len(recordings) > 120
                          or sum(len(r["wav"]) for r in recordings) > KEEP_BYTES):
        recordings.pop(0)


def list_recordings():
    with _rec_lock:
        _trim()
        return [{k: v for k, v in r.items() if k != "wav"} for r in recordings]


def get_recording(rid=None, kind=None, to_us=None):
    """One recording by id, or the newest one matching kind / to_us."""
    with _rec_lock:
        for r in reversed(recordings):
            if rid is not None:
                if r["id"] == rid:
                    return r
                continue
            if (kind is None or r["kind"] == kind) and (to_us is None or r["to_us"] == to_us):
                return r
    return None


def clear_recordings():
    with _rec_lock:
        recordings.clear()


def play(rec):
    """Play a recording on this PC (your headset). Returns False if there's no audio player, so the
    screen can play it instead. Either way the listener ignores the replay so it isn't recorded again."""
    voice.speaking["until"] = max(voice.speaking["until"], time.time() + rec["seconds"] + 1.0)
    try:
        import io
        import pygame
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        snd = pygame.mixer.Sound(io.BytesIO(rec["wav"]))
        snd.set_volume(max(0, min(100, voice.settings.get("volume", 80))) / 100)
        snd.play()
        return True
    except Exception:
        return False


def on_your_transmission(wav, seconds):
    """You transmitted on vPilot: keep it for playback, then check it as a readback."""
    rec = record(wav, seconds, "you")
    if settings["enabled"]:
        handle_readback(wav, seconds, rec)


def handle_transmission(wav, seconds, rec=None):
    """One ATC transmission heard on frequency."""
    if not settings["enabled"] or not ai.ready()["listener"] or not ctx["callsign"]:
        return
    prompt = f"ATC radio. Aircraft {ctx['callsign']} {ctx['telephony']}. " + " ".join(ctx["fixes"][:20])
    text = ai.transcribe(wav, seconds, prompt)
    if rec is not None and text:
        rec["text"] = text
    if not text or not addressed_to_us(text, ctx["callsign"]):
        return
    p = parse_instruction(text)
    if not p.get("to_us"):
        return
    if rec is not None:
        rec.update(to_us=True, station=p.get("station", ""))
    entry = _add({"kind": "atc", "text": text, "station": p.get("station", ""), "items": p.get("items") or {},
                  "readback": p.get("readback") or [], "summary": p.get("summary", ""), "status": "awaiting readback"})
    entry["ts"] = time.time()
    pending.clear()
    pending.update(entry)


def handle_readback(wav, seconds, rec=None):
    """Your transmission on vPilot: check it against the pending instruction."""
    if not ai.ready()["listener"]:
        return
    text = ai.transcribe(wav, seconds, f"Pilot readback. Aircraft {ctx['callsign']}.")
    if not text:
        return
    if rec is not None:
        rec["text"] = text
    entry = _add({"kind": "readback", "text": text, "status": ""})
    if not pending or time.time() - pending.get("ts", 0) > 120:
        entry["status"] = "no instruction to check"
        return
    result = check_readback(pending["items"], pending["readback"] or list(pending["items"].keys()), text)
    wrong = [k for k, ok in result.items() if not ok]
    entry["check"] = result
    if wrong:
        entry["status"] = "check: " + ", ".join(k.replace("_ft", "").replace("_kt", "").replace("_", " ") for k in wrong)
        pending["status"] = "readback mismatch"
    else:
        entry["status"] = "readback correct"
        pending["status"] = "read back"
        if settings["autofill"]:
            done = autofill(pending["items"])
            if done:
                entry["set"] = done
    for e in log:
        if e.get("ts") == pending.get("ts") and e["kind"] == "atc":
            e["status"] = pending["status"]


# --- audio capture -------------------------------------------------------------------------------
class Segmenter:
    """Splits 16 kHz mono PCM into speech segments with WebRTC VAD (or an energy gate if it's missing)."""
    FRAME = 480  # 30 ms

    def __init__(self, on_segment):
        self.on_segment = on_segment
        self.buf = b""
        self.cur = []
        self.voiced = 0
        self.silent = 0
        self.skipped = 0
        self.wait_pause = False
        try:
            import webrtcvad
            self.vad = webrtcvad.Vad(2)
        except ImportError:
            self.vad = None

    def _is_speech(self, frame):
        if self.vad:
            return self.vad.is_speech(frame, 16000)
        import array
        a = array.array("h", frame)
        return (sum(x * x for x in a) / len(a)) ** 0.5 > 900

    def feed(self, pcm, blocked=False):
        self.buf += pcm
        while len(self.buf) >= self.FRAME * 2:
            frame, self.buf = self.buf[:self.FRAME * 2], self.buf[self.FRAME * 2:]
            if blocked:
                self.cur, self.voiced, self.silent = [], 0, 0
                continue
            speech = self._is_speech(frame)
            if self.wait_pause:         # after nonstop sound, wait for a real pause before listening again
                self.wait_pause = speech
                continue
            if speech:
                self.cur.append(frame)
                self.voiced += 1
                self.silent = 0
            elif self.cur:
                self.cur.append(frame)
                self.silent += 1
                if self.silent >= 25:   # 750 ms of quiet ends the transmission
                    self._emit()
            if len(self.cur) >= 700:    # 21 s with no pause: engine noise, music or an ATIS loop, not a call
                self.cur, self.voiced, self.silent = [], 0, 0
                self.skipped += 1
                self.wait_pause = True

    def _emit(self):
        if self.voiced >= 12:           # at least ~0.35 s of speech
            pcm = b"".join(self.cur)
            self.on_segment(pcm, len(pcm) / 32000)
        self.cur, self.voiced, self.silent = [], 0, 0


def list_outputs():
    try:
        import pyaudiowpatch as pa
        p = pa.PyAudio()
        out = [{"id": d["index"], "name": d["name"]} for d in p.get_loopback_device_info_generator()]
        p.terminate()
        return out
    except Exception:
        return []


def _capture():
    import numpy as np
    import pyaudiowpatch as pa
    from ptt import to_wav
    def heard(pcm, secs):
        wav = to_wav(pcm)
        rec = record(wav, secs, "radio") if settings["record"] else None
        _segments.put((wav, secs, rec))
    seg = Segmenter(heard)
    p = pa.PyAudio()
    try:
        if settings["device"] is not None:
            dev = p.get_device_info_by_index(int(settings["device"]))
        else:
            spk = p.get_device_info_by_index(p.get_host_api_info_by_type(pa.paWASAPI)["defaultOutputDevice"])
            dev = next((d for d in p.get_loopback_device_info_generator() if spk["name"] in d["name"]), None)
        if not dev:
            raise RuntimeError("no loopback device found")
        rate, ch = int(dev["defaultSampleRate"]), dev["maxInputChannels"]
        listening = settings["enabled"] and ai.ready()["listener"]
        status.update(state="listening" if listening else "recording", device=dev["name"], error="")
        stream = p.open(format=pa.paInt16, channels=ch, rate=rate, input=True, input_device_index=dev["index"],
                        frames_per_buffer=int(rate * 0.1))
        while _want_capture():
            data = np.frombuffer(stream.read(int(rate * 0.1), exception_on_overflow=False), dtype=np.int16)
            mono = data.reshape(-1, ch).mean(axis=1)
            n = int(len(mono) * 16000 / rate)
            res = np.interp(np.linspace(0, len(mono) - 1, n), np.arange(len(mono)), mono).astype(np.int16)
            blocked = voice.speaking["now"] or time.time() < voice.speaking["until"]
            seg.feed(res.tobytes(), blocked)
        stream.close()
    finally:
        p.terminate()
        status["state"] = "off"


def _want_capture():
    """Listen while the ATC listener is on, or while you're flying with radio playback on."""
    listening = settings["enabled"] and ai.ready()["listener"]
    return listening or (settings["record"] and bool(sim.state.get("connected")))


def _capture_loop():
    while True:
        if _want_capture():
            try:
                _capture()
            except Exception as e:
                status.update(state="off", error=f"Can't capture audio: {e}")
                time.sleep(10)
        time.sleep(1)


def _worker():
    while True:
        wav, secs, rec = _segments.get()
        try:
            handle_transmission(wav, secs, rec)
        except Exception as e:
            status["error"] = str(e)


def start():
    threading.Thread(target=_capture_loop, daemon=True).start()
    threading.Thread(target=_worker, daemon=True).start()
