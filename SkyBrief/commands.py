"""Copilot voice/typed commands: set phrases -> sim events, with a spoken readback.

    handle("heading two seven zero")  ->  sets the heading bug, copilot says "Heading two seven zero"

Works with what the offline speech recognizer hears (number words) and with typed text.
Natural speech ("could you grab the gear?") is handled by the assistant (your AI keys), which turns it
into one of these set phrases first.
"""
import re

import callouts
import sim
import voice

ONES = {"zero": 0, "oh": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
        "eight": 8, "nine": 9, "niner": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
        "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
DIGIT_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "niner"]


def _spoken_digits(s):
    return " ".join(DIGIT_WORDS[int(c)] if c.isdigit() else ("decimal" if c == "." else c) for c in str(s))


def _words_to_number(words):
    """['two','seven','zero'] -> '270'; ['one','zero','thousand'] -> '10000'; ['twenty','five','hundred'] -> '2500'."""
    if not words:
        return None
    if all(w in ONES and ONES[w] < 10 for w in words):
        return "".join(str(ONES[w]) for w in words)
    total, cur, digits = 0, 0, []

    def flush():
        nonlocal cur
        if digits:
            if cur and cur % 10 == 0 and cur < 100 and len(digits) == 1:
                cur += digits[0]                      # twenty five
            else:
                cur += int("".join(map(str, digits)))  # one zero (thousand)
            digits.clear()
    for w in words:
        if w in ONES and ONES[w] < 10:
            digits.append(ONES[w])
            continue
        flush()
        if w in ONES:
            cur += ONES[w]
        elif w in TENS:
            cur += TENS[w]
        elif w == "hundred":
            cur = (cur or 1) * 100
        elif w == "thousand":
            total += (cur or 1) * 1000
            cur = 0
    flush()
    return str(total + cur)


def normalize(text):
    t = str(text or "").lower().replace("-", " ")
    t = re.sub(r"[,!?;]", " | ", t)  # a pause ends a number: "one one thousand, one two five"
    t = re.sub(r"\b(decimal|point|dot)\b", " . ", t)
    toks = t.split()
    out, run = [], []
    numeric = set(ONES) | set(TENS) | {"hundred", "thousand"}

    def flush():
        if run:
            out.append(_words_to_number(run))
            run.clear()
    for tok in toks:
        if tok == "|":
            flush()
            continue
        label = not run and out and out[-1] in ("v", "com", "nav") and tok in ("one", "two")
        if tok in numeric and not label:
            run.append(tok)
        else:
            flush()
            out.append(tok)
    flush()
    s = " ".join(out)
    s = re.sub(r"(\d+) \. (\d+)", r"\1.\2", s)       # 125 . 9 -> 125.9
    s = re.sub(r"\bv one\b|\bv1\b", "v1", s)
    s = re.sub(r"\bv r\b|\bvr\b", "vr", s)
    s = re.sub(r"\bv two\b|\bv 2\b|\bv2\b", "v2", s)
    s = re.sub(r"\bcom (one|1)\b", "com1", s)
    s = re.sub(r"\bcom (two|2)\b", "com2", s)
    s = re.sub(r"\bauto throttle\b", "autothrottle", s)
    return re.sub(r"\s+", " ", s).strip()


class Result:
    def __init__(self, ok, readback, events=None, ask=False):
        self.ok, self.readback, self.events, self.ask = ok, readback, events or [], ask

    def as_dict(self):
        return {"ok": self.ok, "readback": self.readback, "events": self.events, "ask": self.ask}


def parse(text, data=None, profile=None):
    """Turn a phrase into sim events. Returns a Result (nothing is sent yet)."""
    s = normalize(text)
    d = data or {}
    prof = profile or {}
    m = re.search(r"\bgear (up|down)\b", s)
    if m:
        return Result(True, f"Gear {m.group(1)}", [("GEAR_UP" if m.group(1) == "up" else "GEAR_DOWN", 0)])

    m = re.search(r"\bflaps? (up|\d+)\b", s)
    if m:
        want = m.group(1).upper()
        names = [f[0] for f in (prof.get("flaps") or [])]
        n = d.get("flaps_positions") or (len(names) if names else 0)
        if names and want in names:
            idx = names.index(want)
        elif want == "UP":
            idx = 0
        elif want.isdigit() and n and int(want) < n:
            idx = int(want)
        else:
            return Result(False, f"Unable, no flaps {m.group(1)}", ask=True)
        n = n or len(names)
        value = round(idx / max(1, n - 1) * 16383)
        spoken = "up" if want == "UP" else (names[idx] if names else str(idx))
        return Result(True, f"Flaps {spoken}", [("FLAPS_SET", value)])

    m = re.search(r"\bheading (\d{1,3})\b", s)
    if m:
        h = int(m.group(1)) % 360
        return Result(True, f"Heading {_spoken_digits(str(h).zfill(3))}", [("HEADING_BUG_SET", h)])

    m = re.search(r"\bflight level (\d{2,3})\b", s)
    if m:
        alt = int(m.group(1)) * 100
        return Result(True, f"Flight level {_spoken_digits(m.group(1))} set", [("AP_ALT_VAR_SET_ENGLISH", alt)])
    m = re.search(r"\b(?:altitude|climb|descend)(?: and maintain| to)? (\d{3,5})\b", s)
    if m:
        alt = int(m.group(1))
        return Result(True, f"Altitude {alt:,} set", [("AP_ALT_VAR_SET_ENGLISH", alt)])

    m = re.search(r"\bvertical speed (minus |down |negative )?(\d{2,4})\b", s)
    if m:
        vs = int(m.group(2)) * (-1 if m.group(1) else 1)
        word = "down" if vs < 0 else "up"
        return Result(True, f"Vertical speed {abs(vs):,} {word}",
                      [("AP_VS_VAR_SET_ENGLISH", vs & 0xFFFFFFFF), ("AP_VS_ON", 0)])

    if re.search(r"\b(flight level change|level change|flc)\b", s):
        return Result(True, "Flight level change", [("FLIGHT_LEVEL_CHANGE_ON", 0)])

    m = re.search(r"\bspeed (\d{2,3})\b", s)
    if m:
        return Result(True, f"Speed {int(m.group(1))}", [("AP_SPD_VAR_SET", int(m.group(1)))])

    if re.search(r"\b(arm )?approach\b", s) and not re.search(r"\btune\b|\bcom", s):
        return Result(True, "Approach armed", [("AP_APR_HOLD_ON", 0)])
    if re.search(r"\b(arm )?nav\b|\bnavigation\b", s):
        return Result(True, "NAV", [("AP_NAV1_HOLD_ON", 0)])

    m = re.search(r"\b(?:autopilot (on|off|engage|disconnect)|(engage|disconnect) (?:the )?autopilot)\b", s)
    if m:
        on = (m.group(1) or m.group(2)) in ("on", "engage")
        return Result(True, "Autopilot on" if on else "Autopilot off", [("AUTOPILOT_ON" if on else "AUTOPILOT_OFF", 0)])

    m = re.search(r"\bautothrottle (on|off|arm|disconnect)\b", s)
    if m:
        on = m.group(1) in ("on", "arm")
        armed = d.get("at_arm")
        ev = [] if armed is not None and bool(armed) == on else [("AUTO_THROTTLE_ARM", 0)]
        return Result(True, "Autothrottle on" if on else "Autothrottle off", ev)

    m = re.search(r"\bsquawk (\d{4})\b", s)
    if m and all(c in "01234567" for c in m.group(1)):
        return Result(True, f"Squawk {_spoken_digits(m.group(1))}", [("XPNDR_SET", int(m.group(1), 16))])

    m = re.search(r"\b(\d{3}\.\d{1,3})\b", s)
    if m and re.search(r"\b(tune|com1|com2|frequency|contact|approach|tower|ground|center|departure)\b", s):
        radio = "com1" if "com1" in s else "com2" if "com2" in s else None
        slot = "active" if "active" in s else "standby" if "standby" in s else None
        if not radio or not slot:
            return Result(False, f"Which radio, com one or com two, standby or active, for {_spoken_digits(m.group(1))}?", ask=True)
        hz = int(round(float(m.group(1)) * 1_000_000))
        ev = {("com1", "standby"): "COM_STBY_RADIO_SET_HZ", ("com1", "active"): "COM_RADIO_SET_HZ",
              ("com2", "standby"): "COM2_STBY_RADIO_SET_HZ", ("com2", "active"): "COM2_RADIO_SET_HZ"}[(radio, slot)]
        return Result(True, f"{_spoken_digits(m.group(1))} in com {'one' if radio == 'com1' else 'two'} {slot}", [(ev, hz)])

    m = re.search(r"\bminimums (\d{2,4})\b", s)
    if m:
        callouts.pilot.ctx["min_override"] = int(m.group(1))
        return Result(True, f"Minimums {int(m.group(1))} set")

    if re.search(r"\b(altimeter|baro) (standard|std)\b|\bset standard\b", s):
        return Result(True, "Altimeter standard", [("KOHLSMAN_SET", int(1013.25 * 16))])
    m = re.search(r"\b(?:altimeter|qnh|baro) (\d{2}\.\d{2}|\d{4}|\d{3})\b", s)
    if m:
        v = m.group(1)
        if "." in v:
            hpa = float(v) * 33.8639
        elif len(v) == 4 and 2700 <= int(v) <= 3200:
            hpa = int(v) / 100 * 33.8639          # inHg said as four digits: 2992
        else:
            hpa = int(v) if 900 <= int(v) <= 1100 else None  # hPa: 1013
        if hpa:
            return Result(True, f"Altimeter {_spoken_digits(v)}", [("KOHLSMAN_SET", int(hpa * 16))])

    vs_set = {}
    for key in ("v1", "vr", "v2"):
        m = re.search(rf"\b{key} (\d{{2,3}})\b", s)
        if m:
            vs_set[key] = int(m.group(1))
    if vs_set:
        callouts.pilot.ctx["vspeeds"].update(vs_set)
        return Result(True, ", ".join(f"{k.upper()} {v}" for k, v in vs_set.items()) + " set")

    return Result(False, "Say again?", ask=True)


def handle(text, speak=True):
    r = parse(text, sim.state.get("data") or {}, callouts.pilot.profile)
    for name, value in r.events:
        sim.send(name, value)
    if speak:
        voice.say(r.readback, "readback")
    out = r.as_dict()
    out["heard"] = text
    out["sim_connected"] = sim.state.get("connected", False)
    return out
