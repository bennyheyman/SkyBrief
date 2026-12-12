"""SkyBrief stress test: every system, run many times with varied inputs, checked against an independent answer.

    python tools/stress.py              # 90 runs of every system
    python tools/stress.py --runs 20 --only metar,commands
    python tools/stress.py --report out.md

Each run uses its own random seed (shown on failure), so any failure can be replayed exactly with --seed.
Nothing touches the network, your real settings, your logbook or MSFS: it all runs in a temporary folder.
"""
import argparse
import contextlib
import copy
import io
import json
import math
import os
import random
import re
import shutil
import sys
import tempfile
import time
import traceback
import xml.etree.ElementTree as ET
import zlib

HOME = tempfile.mkdtemp(prefix="skybrief-stress-")
os.environ["SKYBRIEF_HOME"] = HOME
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests  # noqa: E402


# ---- offline: any real network call fails fast, like a PC with no internet -------------------------
class Offline(requests.ConnectionError):
    pass


def _offline(*a, **k):
    raise Offline("offline (stress test)")


requests.get = requests.post = requests.request = _offline
requests.Session.request = lambda self, *a, **k: _offline()

import account  # noqa: E402
import ai  # noqa: E402
import assistant  # noqa: E402
import atc_listener as A  # noqa: E402
import callouts  # noqa: E402
import checklists  # noqa: E402
import commands  # noqa: E402
import copilot  # noqa: E402
import demo  # noqa: E402
import diagnostics  # noqa: E402
import hoppie  # noqa: E402
import logbook  # noqa: E402
import msfs_setup  # noqa: E402
import runways  # noqa: E402
import sim  # noqa: E402
import simbrief  # noqa: E402
import vatsim  # noqa: E402
import voice  # noqa: E402
import wx  # noqa: E402

import logging  # noqa: E402
logging.disable(logging.CRITICAL)
SENT = []
sim.send = lambda e, v=0: SENT.append((e, int(v))) or True
voice.settings["enabled"] = False      # don't queue audio


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)


DIG = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "niner"]
ONES_W = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
          "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS_W = {2: "twenty", 3: "thirty", 4: "forty", 5: "fifty", 6: "sixty", 7: "seventy", 8: "eighty", 9: "ninety"}


def digits_spoken(s, rng=None):
    w = DIG if rng is None or rng.random() < .7 else ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
    return " ".join(w[int(c)] if c.isdigit() else ("point" if c == "." else c) for c in str(s))


def two_digit(n):
    if n < 20:
        return ONES_W[n]
    return TENS_W[n // 10] + ("" if n % 10 == 0 else " " + ONES_W[n % 10])


def thousands_spoken(ft, rng):
    """10000 -> 'one zero thousand' or 'ten thousand'; 12500 -> 'one two thousand five hundred'."""
    th, rest = divmod(ft, 1000)
    if th >= 10 and rng.random() < .5:
        s = digits_spoken(str(th)) + " thousand"
    else:
        s = two_digit(th) + " thousand"
    if rest:
        s += " " + ONES_W[rest // 100] + " hundred"
    return s


def group_form(num):
    """ATC style flight numbers: 1234 -> 'twelve thirty four', 905 -> 'nine zero five', 100 -> 'one hundred'."""
    s = str(num)
    if len(s) == 4 and s[2] != "0":
        return two_digit(int(s[:2])) + " " + two_digit(int(s[2:]))
    if len(s) == 4 and s[2:] == "00":
        return two_digit(int(s[:2])) + " hundred"
    if len(s) == 3 and s[1:] == "00":
        return ONES_W[int(s[0])] + " hundred"
    if len(s) == 2 and s[0] != "0":
        return two_digit(int(s))
    return digits_spoken(s)


# =====================================================================================================
# Systems. Each takes (rng) and raises on a problem.
# =====================================================================================================
def t_metar(rng):
    parts = ["KXYZ", f"{rng.randint(1, 28):02d}{rng.randint(0, 23):02d}{rng.choice(['51', '53', '56'])}Z"]
    if rng.random() < .2:
        parts.append(rng.choice(["AUTO", "COR"]))
    # wind
    r = rng.random()
    if r < .1:
        parts.append("00000KT")
    elif r < .2:
        parts.append(f"VRB{rng.randint(2, 5):02d}KT")
    else:
        spd = rng.randint(3, 45)
        g = f"G{spd + rng.randint(5, 20)}" if rng.random() < .3 else ""
        parts.append(f"{rng.randrange(10, 370, 10):03d}{spd:02d}{g}{rng.choice(['KT', 'KT', 'MPS'])}")
        if rng.random() < .15:
            parts.append("200V280")
    # visibility (truth in statute miles)
    r = rng.random()
    if r < .25:
        v = rng.choice([1, 2, 3, 4, 5, 6, 7, 10]); parts.append(f"{v}SM"); vis = v
    elif r < .38:
        fr = rng.choice(["1/4", "1/2", "3/4"]); parts.append(fr + "SM"); vis = eval(fr)
    elif r < .50:
        w, fr = rng.choice([1, 2]), rng.choice(["1/4", "1/2", "3/4"]); parts += [str(w), fr + "SM"]; vis = w + eval(fr)
    elif r < .56:
        parts.append("M1/4SM"); vis = 0
    elif r < .62:
        parts.append("P6SM"); vis = 7
    elif r < .85:
        m = rng.choice([200, 600, 800, 1200, 1500, 3000, 4000, 5000, 8000, 9999]); parts.append(f"{m:04d}"); vis = 10 if m == 9999 else m / 1609
    else:
        parts.append("CAVOK"); vis = 10
    cav = "CAVOK" in parts
    if rng.random() < .2 and not cav:
        parts.append(f"R{rng.randint(1, 36):02d}{rng.choice(['L', 'R', ''])}/{rng.choice(['P', 'M', ''])}{rng.randint(6, 60) * 100:04d}FT")
    if rng.random() < .4 and not cav:
        parts.append(rng.choice(["-RA", "+TSRA", "BR", "FG", "-SN", "HZ", "VCSH", "-DZ BR", "FZFG", "+SHRA"]))
    # clouds (truth: lowest BKN/OVC/VV)
    ceiling = None
    if not cav:
        if rng.random() < .15:
            parts.append(rng.choice(["CLR", "SKC", "NSC", "NCD"]))
        else:
            h = 0
            for _ in range(rng.randint(0, 3)):
                h += rng.randint(2, 60)
                cov = rng.choice(["FEW", "SCT", "BKN", "OVC", "VV"] if h < 10 else ["FEW", "SCT", "BKN", "OVC"])
                suffix = rng.choice(["", "", "", "CB", "TCU", "///"]) if cov != "VV" else ""
                parts.append(f"{cov}{h:03d}{suffix}")
                if cov in ("BKN", "OVC", "VV") and ceiling is None:
                    ceiling = h * 100
    t = rng.randint(-20, 40)
    parts.append(f"{'M' if t < 0 else ''}{abs(t):02d}/{'M' if t - 3 < 0 else ''}{abs(t - 3):02d}")
    parts.append(rng.choice([f"A{rng.randint(2850, 3100)}", f"Q{rng.randint(960, 1050)}"]))
    if rng.random() < .5:
        parts += ["RMK", "AO2", "SLP135", rng.choice(["OVC001", "BKN002", "CB DSNT N", "T01720106"])]
    metar = " ".join(parts)
    d = wx.decode(metar)
    c = ceiling if ceiling is not None else 99999
    exp = "LIFR" if c < 500 or vis < 1 else "IFR" if c < 1000 or vis < 3 else "MVFR" if c <= 3000 or vis <= 5 else "VFR"
    check(d["category"] == exp, f"{metar!r}: category {d['category']}, expected {exp} (vis {vis:g} SM, ceiling {ceiling})")
    check(any(l.startswith(("Visibility", "Ceiling")) for l in d["lines"]), f"{metar!r}: no visibility line: {d['lines']}")
    if ceiling is not None:
        check(any(f"{ceiling:,} ft" in l for l in d["lines"]), f"{metar!r}: ceiling {ceiling} ft not shown: {d['lines']}")


def t_briefing(rng):
    raw = copy.deepcopy(demo.OFP)
    ops = rng.sample(range(10), rng.randint(0, 5))
    if 0 in ops: raw["navlog"]["fix"] = raw["navlog"]["fix"][0] if isinstance(raw["navlog"]["fix"], list) else raw["navlog"]["fix"]  # SimBrief sends one fix as an object
    if 1 in ops: raw["alternate"] = rng.choice([{}, "", None])                       # no alternate filed
    if 2 in ops: raw["params"]["units"] = rng.choice(["kgs", "lbs"])
    if 3 in ops:
        for sec in ("origin", "destination", "alternate"):
            if isinstance(raw.get(sec), dict): raw[sec]["metar"] = rng.choice(["", None, raw[sec].get("metar")])
    if 4 in ops: raw["general"]["avg_wind_comp"] = rng.choice(["-35", "0", "", "abc"])
    if 5 in ops: raw["times"]["est_time_enroute"] = rng.choice(["0", "", "86399"])
    if 6 in ops: raw["navlog"] = rng.choice([{}, {"fix": []}, ""])
    if 7 in ops: raw["weights"]["pax_count"] = rng.choice(["", "0", None])
    if 8 in ops: raw["fuel"]["extra"] = rng.choice(["", None, "-100"])
    if 9 in ops: raw["atc"]["callsign"] = rng.choice(["", "N601GX", None])
    o = simbrief.summarize(raw)
    for k in ("origin", "destination", "alternate"):
        if o.get(k):
            o[k]["decoded"] = wx.decode(o[k].get("metar"))
    import app
    for units in ("auto", "kg", "lbs"):
        oc = app.convert_units(copy.deepcopy(o), units)
        txt = simbrief.briefing_text(oc)
        check(isinstance(txt, str) and len(txt) > 30, f"briefing too short: {txt!r}")
    check(o["origin"]["icao"] == "KSAN" and o["destination"]["icao"] == "KLAS", "airports lost")


PROF = callouts.profile_for("iniBuilds Global Jet")
FLAP_NAMES = [f[0] for f in PROF["flaps"]]


def t_commands(rng):
    data = {"flaps_positions": len(FLAP_NAMES), "at_arm": rng.choice([True, False, None])}
    kind = rng.choice(["gear", "flaps", "heading", "alt", "fl", "vs", "speed", "squawk", "freq", "baro", "vspeed", "ap", "junk"])
    typed = rng.random() < .2
    if kind == "gear":
        w = rng.choice(["up", "down"]); text, exp = f"gear {w}", [("GEAR_UP" if w == "up" else "GEAR_DOWN", 0)]
    elif kind == "flaps":
        idx = rng.randrange(len(FLAP_NAMES)); name = FLAP_NAMES[idx]
        said = "up" if name == "UP" else (name if typed else two_digit(int(name)))
        text, exp = f"flaps {said}", [("FLAPS_SET", round(idx / (len(FLAP_NAMES) - 1) * 16383))]
    elif kind == "heading":
        h = rng.randint(1, 360); text = f"heading {h:03d}" if typed else f"heading {digits_spoken(f'{h:03d}', rng)}"
        exp = [("HEADING_BUG_SET", h % 360)]
    elif kind == "alt":
        ft = rng.randrange(1000, 18000, rng.choice([500, 1000]))
        verb = rng.choice(["climb and maintain", "descend and maintain", "climb to", "descend to", "altitude"])
        text, exp = f"{verb} {ft if typed else thousands_spoken(ft, rng)}", [("AP_ALT_VAR_SET_ENGLISH", ft)]
    elif kind == "fl":
        fl = rng.randrange(180, 460, 10); text = f"{rng.choice(['climb', 'descend', 'climb and maintain', ''])} flight level {digits_spoken(fl, rng)}".strip()
        exp = [("AP_ALT_VAR_SET_ENGLISH", fl * 100)]
    elif kind == "vs":
        v = rng.randrange(300, 4100, 100) * rng.choice([1, -1])
        mag = abs(v); th, hu = divmod(mag, 1000)
        sp = (ONES_W[th] + " thousand" if th else "") + (" " + ONES_W[hu // 100] + " hundred" if hu else "")
        text = f"vertical speed {rng.choice(['minus', 'down']) + ' ' if v < 0 else ''}{mag if typed else sp.strip()}"
        exp = [("AP_VS_VAR_SET_ENGLISH", v & 0xFFFFFFFF), ("AP_VS_ON", 0)]
    elif kind == "speed":
        s = rng.randint(140, 330); text, exp = f"speed {s if typed else digits_spoken(s, rng)}", [("AP_SPD_VAR_SET", s)]
    elif kind == "squawk":
        code = "".join(str(rng.randint(0, 7)) for _ in range(4)); text = f"squawk {code if typed else digits_spoken(code, rng)}"
        exp = [("XPNDR_SET", int(code, 16))]
    elif kind == "freq":
        mhz = rng.randrange(118000, 137000, 25) / 1000; f = f"{mhz:.3f}".rstrip("0").rstrip(".")
        if "." not in f: f += ".0"
        radio, slot = rng.choice(["com1", "com2"]), rng.choice(["standby", "active"])
        rs = {"com1": "com one", "com2": "com two"}[radio] if not typed else radio
        text = f"tune {rs} {slot} {f if typed else digits_spoken(f, rng)}"
        ev = {("com1", "standby"): "COM_STBY_RADIO_SET_HZ", ("com1", "active"): "COM_RADIO_SET_HZ",
              ("com2", "standby"): "COM2_STBY_RADIO_SET_HZ", ("com2", "active"): "COM2_RADIO_SET_HZ"}[(radio, slot)]
        exp = [(ev, int(round(float(f) * 1e6)))]
    elif kind == "baro":
        if rng.random() < .5:
            inhg = rng.randint(2850, 3100); text = f"altimeter {digits_spoken(inhg, rng) if not typed else f'{inhg / 100:.2f}'}"
            exp = [("KOHLSMAN_SET", int(inhg / 100 * 33.8639 * 16))]
        else:
            hpa = rng.randint(960, 1050); text = f"{rng.choice(['qnh', 'altimeter'])} {digits_spoken(hpa, rng) if not typed else hpa}"
            exp = [("KOHLSMAN_SET", int(hpa * 16))]
    elif kind == "vspeed":
        key, v = rng.choice(["v1", "vr", "v2"]), rng.randint(105, 160)
        lab = {"v1": "v one", "vr": "v r", "v2": "v two"}[key]
        r = commands.parse(f"{lab} {digits_spoken(v, rng)}", data, PROF)
        check(r.ok and callouts.pilot.ctx["vspeeds"].get(key) == v, f"{lab} {v}: got {callouts.pilot.ctx['vspeeds']} ({r.readback})")
        return
    elif kind == "ap":
        text, exp = rng.choice([("autopilot on", [("AUTOPILOT_ON", 0)]), ("disconnect autopilot", [("AUTOPILOT_OFF", 0)]),
                                ("arm approach", [("AP_APR_HOLD_ON", 0)]), ("nav", [("AP_NAV1_HOLD_ON", 0)]),
                                ("flight level change", [("FLIGHT_LEVEL_CHANGE_ON", 0)])])
    else:
        text = " ".join(rng.choice(["the", "please", "coffee", "uh", "check", "seven", "banana", "x", "", "!!", "über", "∆"]) for _ in range(rng.randint(0, 6)))
        r = commands.parse(text, data, PROF)
        check(not r.ok or r.events == [] or text, f"junk {text!r} did something: {r.events}")
        return
    if rng.random() < .2:
        text = rng.choice(["please ", "okay ", ""]) + text + rng.choice([" please", " thanks", ""])
    r = commands.parse(text, data, PROF)
    check(r.ok and r.events == exp, f"{text!r}: got {r.events} ({r.readback!r}), expected {exp}")
    check(r.readback and "None" not in r.readback, f"{text!r}: bad readback {r.readback!r}")


def t_clearance(rng):
    dest = rng.choice(["KLAS", "KJFK", "EGLL", "KSFO", "CYYZ"])
    alt = rng.choice([5000, 7000, 10000, 17000, 23000])
    fl = rng.choice([310, 350, 410])
    sq = "".join(str(rng.randint(0, 7)) for _ in range(4))
    fq = f"{rng.randrange(118000, 137000, 25) / 1000:.3f}"
    sid = rng.choice(["PADRZ2", "LOOP7", "TRM3", "DUBLN5"])
    alt_txt = rng.choice([f"MAINT {alt}", f"CLIMB AND MAINTAIN {alt}", f"CLB TO {alt}", f"MAINTAIN {alt}" if alt < 18000 else f"MAINT FL{alt // 100}",
                          f"CLIMB VIA SID EXCEPT MAINT {alt}"])
    fq_txt = rng.choice([f"DEP FREQ {fq}", f"DEP FREQ IS {fq}", f"DEPARTURE FREQ {fq}", f"NEXT FREQ {fq}"])
    sq_txt = rng.choice([f"SQUAWK {sq}", f"SQK {sq}", f"XPDR {sq}", f"SQUAWK {sq}"])
    head = rng.choice([f"CLRD TO {dest}", f"CLEARED TO {dest} AIRPORT", f"PDC 001 CLRD TO {dest}"])
    text = f"{head} OFF RWY 28R VIA {sid} {rng.choice(['TRM', 'JLI'])} THEN AS FILED {alt_txt} EXP FL{fl} 10 MIN AFT DEP {fq_txt} {sq_txt}"
    if rng.random() < .3:
        text = text.lower()
    c = copilot.parse_clearance(text)
    check(c is not None, f"not recognized: {text}")
    a = int(c["A"]) if c["A"] else 0
    a = a * 100 if a and a < 1000 else a
    check(c["C"] == dest, f"limit {c['C']!r} != {dest}: {text}")
    check(c["R"] == sid, f"route {c['R']!r} != {sid}: {text}")
    check(a == alt, f"altitude {c['A']!r} != {alt}: {text}")
    check(c["F"] and abs(float(c["F"]) - float(fq)) < 1e-6, f"freq {c['F']!r} != {fq}: {text}")
    check(c["T"] == sq, f"squawk {c['T']!r} != {sq}: {text}")


def _rand_callsign(rng):
    if rng.random() < .4:
        tail = "N" + str(rng.randint(1, 999)) + "".join(rng.choice("ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(rng.randint(0, 2)))
        return tail
    code = rng.choice(list(A.AIRLINES))
    return code + str(rng.choice([rng.randint(1, 99), rng.randint(100, 999), rng.randint(1000, 9999)]))


PH = {v: k for k, v in A.PHON.items() if k not in ("alfa", "juliet", "xray")}


def _spoken_cs(cs, rng, short=False):
    m = re.match(r"^([A-Z]{3})(\d+)$", cs)
    if m:
        num = m.group(2)
        return f"{A.AIRLINES[m.group(1)]} " + (group_form(num) if rng.random() < .6 else digits_spoken(num))
    body = cs[1:]
    if short and len(body) >= 3:
        body = body[-3:]
    sp = " ".join(PH[ch.lower()] if ch.isalpha() else DIG[int(ch)] for ch in body)
    return (sp if short else "november " + sp)


def t_atc_callsign(rng):
    me = _rand_callsign(rng)
    inst = rng.choice(["descend and maintain one one thousand", "turn left heading two seven zero", "contact socal approach one two five point three five",
                       "cleared to land runway two six left", "squawk four five two one"])
    short = me.startswith("N") and rng.random() < .3 and re.search(r"[A-Z]", me[1:])
    to_us = f"{_spoken_cs(me, rng, short)}, {inst}" if rng.random() < .5 else f"{inst}, {_spoken_cs(me, rng, short)}"
    check(A.addressed_to_us(to_us, me), f"missed a call to {me}: {to_us!r}")
    # someone else: same airline/prefix, different number
    other = me
    while other == me:
        other = _rand_callsign(rng)
        if rng.random() < .6 and re.match(r"^[A-Z]{3}\d+$", me):
            n = me[3:]
            other = me[:3] + rng.choice([n + str(rng.randint(0, 9)), n[:-1] or "7", str(int(n) + 1)])
    not_us = f"{_spoken_cs(other, rng)}, {inst}"
    if other.startswith("N") and me.startswith("N") and other[-3:] == me[-3:]:
        return  # genuinely ambiguous on the radio
    check(not A.addressed_to_us(not_us, me), f"{me} wrongly matched a call to {other}: {not_us!r}")


def t_readback(rng):
    items, said = {}, []
    if rng.random() < .7:
        alt = rng.randrange(2000, 41000, 1000)
        if alt >= 18000:
            items["flight_level"] = alt // 100; said.append(f"flight level {digits_spoken(alt // 100, rng)}")
        else:
            items["altitude_ft"] = alt; said.append(rng.choice([thousands_spoken(alt, rng), str(alt)]))
    if rng.random() < .5:
        h = rng.randint(1, 360); items["heading"] = h; said.append(f"heading {digits_spoken(f'{h:03d}', rng)}")
    if rng.random() < .5:
        f = rng.randrange(118000, 137000, 25) / 1000; items["frequency"] = f"{f:.3f}"
        fs = f"{f:.3f}".rstrip("0").rstrip("."); said.append(rng.choice([digits_spoken(fs, rng), fs]))
    if rng.random() < .5:
        sq = "".join(str(rng.randint(0, 7)) for _ in range(4)); items["squawk"] = sq; said.append(f"squawk {rng.choice([digits_spoken(sq, rng), sq])}")
    if rng.random() < .5:
        n, side = rng.randint(1, 36), rng.choice(["L", "R", "C", ""])
        items["runway"] = f"{n:02d}{side}"
        word = {"L": "left", "R": "right", "C": "center", "": ""}[side]
        said.append(rng.choice([f"runway {digits_spoken(f'{n:02d}', rng)} {word}".strip(), f"runway {n:02d}{side}", f"runway {n} {word}".strip()]))
    if not items:
        return
    rng.shuffle(said)
    text = ", ".join(said) + rng.choice(["", ", one golf x-ray", ", southwest twelve thirty four"])
    res = A.check_readback(items, list(items), text)
    check(all(res.values()), f"correct readback marked wrong: {items} / {text!r} -> {res}")
    # one wrong item
    k = rng.choice(list(items))
    bad = dict(items)
    if k == "runway":
        n = int(re.sub(r"\D", "", items["runway"]))
        bad["runway"] = f"{(n % 36) + 1:02d}" + items["runway"][-1:] if items["runway"][-1:].isalpha() else f"{(n % 36) + 1:02d}"
        if re.sub(r"\D", "", bad["runway"]) in re.sub(r"\D", "", commands.normalize(text)):
            return
    elif k == "frequency":
        bad[k] = f"{float(items[k]) + 1.1:.3f}"
    elif k == "squawk":
        bad[k] = "".join(str((int(c) + 1) % 8) for c in items[k])
    else:
        bad[k] = items[k] + {"altitude_ft": 3000, "flight_level": 20, "heading": 30}.get(k, 1)
    digits = re.sub(r"\D", "", commands.normalize(text))
    if re.sub(r"\D", "", str(bad[k])) in digits:
        return  # the wrong value happens to appear elsewhere in the readback
    res = A.check_readback(bad, [k], text)
    check(not res[k], f"wrong {k} {bad[k]} accepted: {text!r}")


def t_segmenter(rng):
    import numpy as np
    segs = []
    s = A.Segmenter(lambda pcm, secs: segs.append(secs))
    t, expect_speech = 0, 0
    for _ in range(rng.randint(1, 6)):
        dur = rng.uniform(0.2, 3.0)
        n = int(16000 * dur)
        if rng.random() < .5:
            tt = np.arange(n) / 16000
            sig = (np.sin(2 * np.pi * rng.uniform(120, 300) * tt) * np.sin(2 * np.pi * 3 * tt) * 9000 + np.random.default_rng(rng.randint(0, 1 << 30)).normal(0, 800, n))
            expect_speech += dur
        else:
            sig = np.random.default_rng(rng.randint(0, 1 << 30)).normal(0, rng.choice([0, 30, 200]), n)
        pcm = np.clip(sig, -32768, 32767).astype(np.int16).tobytes()
        pos = 0
        while pos < len(pcm):
            step = rng.choice([320, 640, 960, 1600, 3200, 4410])
            s.feed(pcm[pos:pos + step], blocked=rng.random() < .03)
            pos += step
        t += dur
    s.feed(b"\0" * 32000, False)
    t += 1.0
    for d in segs:
        check(0.3 <= d <= t + 0.5, f"segment {d:.2f}s out of range (audio {t:.1f}s)")


def t_hoppie(rng):
    h = hoppie.Hoppie()
    h.logon, h.callsign = "TESTCODE", "N601GX"
    msgs, exp = [], []
    for _ in range(rng.randint(0, 4)):
        st = rng.choice(["KSAN", "KLAS", "EGLL"])
        if rng.random() < .5:
            body = rng.choice(["PDC 001 CLRD TO KLAS VIA PADRZ2 SQUAWK 4521", "HELLO {BRACES}", "MULTI\nLINE\nTEXT", "ÜNICODE ✈", "", "A" * 400])
            msgs.append(f"{{{st} telex {{{body}}}}}"); exp.append(("telex", st))
        else:
            mn = rng.randint(1, 99)
            msgs.append(f"{{{st} cpdlc {{/data2/{mn}//WU/CLIMB TO @FL350@}}}}"); exp.append(("cpdlc", st))
    reply = "ok " + " ".join(msgs)

    class R:
        text = reply
        status_code = 200
        def raise_for_status(self): pass
    orig = requests.post
    hoppie.requests.post = lambda *a, **k: R()
    try:
        h.poll_once()
    finally:
        hoppie.requests.post = orig
    got = [(m.get("type"), m.get("station") or m.get("from")) for m in h.inbox if m.get("direction", "in") == "in"]
    clean = [e for e, b in zip(exp, msgs) if "{BRACES}" not in b]
    check(len(got) >= len(clean), f"lost messages: sent {exp}, got {got}\n{reply[:300]}")


def t_checklist(rng):
    phases = list(copilot.PHASES)
    lists = []
    for _ in range(rng.randint(1, 6)):
        items = []
        for _ in range(rng.randint(1, 10)):
            name = rng.choice(["Battery", "Windshield heat", "APU", "Anti-ice", "Flight controls", "Seat belt sign", "Pitot/static heat",
                               "Engine 1 - start switch", "Fuel (L/R)", "Transponder", "Café lights ✈"])
            state = rng.choice(["ON", "OFF", "START", "CHECKED", "SET", "AS REQUIRED", "1/2", "ARMED"])
            items.append([name, state])
        lists.append({"phase": rng.choice(phases), "name": rng.choice(["Before start", "Taxi", "Before takeoff", "Approach", "Shutdown | final", "Cockpit safety"]), "items": items})
    text = "\n".join(f"## {l['name']} | {l['phase'] if rng.random() < .7 else l['phase'].lower()}\n" + "\n".join(f"{a} - {b}" for a, b in l["items"]) for l in lists)
    if rng.random() < .3:
        text = text.replace("\n", "\r\n")
    got = checklists.from_text(text)
    check(len(got) == len(lists), f"{len(lists)} lists became {len(got)}")
    for g, l in zip(got, lists):
        check(g["phase"] == l["phase"], f"phase {g['phase']} != {l['phase']}")
        check(g["name"] == l["name"], f"name {g['name']!r} != {l['name']!r}")
        check(g["items"] == l["items"], f"items {g['items']} != {l['items']}")
    cid = "stress_" + str(rng.randint(0, 3))
    checklists.save_text(cid, text, aircraft="Stress Jet", match=["stress"])
    back = checklists.from_text(checklists.to_text(cid))
    check(back == got, "round trip through save/to_text changed the checklist")
    checklists.revert(cid)


def t_redact(rng):
    secrets = []
    out = []
    for _ in range(rng.randint(1, 6)):
        kind = rng.choice(["sk", "logon", "pw", "bearer", "hex", "json"])
        s = "".join(rng.choice("ABCDEFabcdef0123456789xyzQRS") for _ in range(rng.randint(10, 40)))
        if kind == "sk": tok = "sk-ant-api03-" + s; out.append(f"Using key {tok} for chat")
        elif kind == "logon": out.append(f"POST hoppie logon={s}&from=N601GX&type=poll")
        elif kind == "pw": out.append(f'{{"email": "a@b.c", "password": "{s}"}}')
        elif kind == "bearer": out.append(f"Authorization: Bearer {s}")
        elif kind == "hex": s = "".join(rng.choice("0123456789abcdef") for _ in range(40)); out.append(f"session {s} ok")
        else: out.append(f'"openai_key": "{s}", "units": "auto"')
        secrets.append(s)
        out.append(rng.choice(["flaps 16 at 3000 ft", "KSAN 111551Z 25008KT", "N601GX landed 26L", "Callout: Minimums"]))
    log = "\n".join(out)
    red = account.redact(log)
    for s in secrets:
        check(s not in red, f"secret survived: {s} in {red!r}")
    for keep in ("flaps 16 at 3000 ft", "N601GX landed 26L", "Callout: Minimums"):
        if keep in log:
            check(keep in red, f"lost normal text {keep!r}")


def t_update_version(rng):
    def v():
        return ".".join(str(rng.randint(0, 12)) for _ in range(rng.randint(1, 4)))
    a, b = v(), v()
    def key(x):
        p = [int(n) for n in x.split(".")]
        while p and p[-1] == 0: p.pop()
        return p
    check(account._newer(a, b) == (key(a) > key(b)), f"_newer({a}, {b}) = {account._newer(a, b)}")


def _flight_samples(rng, apt_lat=36.0729, apt_lon=-115.1650, rwy_hdg=90.0):
    """A whole flight, take-off to stop, with random speeds and step sizes."""
    vr = rng.randint(115, 145)
    dh = rng.choice([200, 250, 0])
    jitter = rng.choice([0, 2, 5])
    step_ft = rng.choice([10, 25, 40, 70])
    base = dict(lat=32.7336, lon=-117.1897, alt=17, alt_agl=0, radio_alt=0, hdg=270, bank=0, ias=0, gs=0, vs=0, on_ground=True,
                overspeed=False, stall=False, flaps_index=2, flaps_positions=5, gear_down=True, spoilers=0, ap_alt=41000, ap_spd=0,
                has_loc=False, loc_dev=0, gs_dev=0, dh=dh, da=0, fuel_lbs=9800, reverser=0, throttle=0, parking_brake=True,
                squawk=1200, taxi_lights=False, seatbelts=True, landing_lights=True, strobes=True, ap_master=False, at_arm=False,
                baro_hg=29.92, com1=124.35, com2=121.5, ap_appr=False)
    out = []

    def s(**k):
        base.update(k)
        d = dict(base)
        if jitter:
            d["ias"] = max(0, d["ias"] + rng.uniform(-jitter, jitter))
        out.append(d)
    s(); s(parking_brake=False, gs=10, throttle=20)
    for ias in list(range(20, vr, rng.choice([3, 5, 8]))) + [vr + 3, vr + 6]:
        s(ias=ias, gs=ias, throttle=95)
    s(on_ground=False, ias=vr + 15, vs=1500, alt=80, alt_agl=60, radio_alt=60, gear_down=True)
    s(gear_down=False, alt=1500, alt_agl=1500, radio_alt=1500, vs=2500)
    s(alt=20000, alt_agl=20000, radio_alt=20000, vs=2000, flaps_index=0)
    s(alt=41000, alt_agl=40000, vs=0, lat=34.5, lon=-116.3)
    s(alt=11000, alt_agl=9000, vs=-2000, lat=35.9, lon=-115.4)
    s(lat=apt_lat, lon=apt_lon - 0.05, alt=5000, alt_agl=3000, radio_alt=3000, vs=-900, ias=180, gear_down=True, flaps_index=4)
    h = 3000
    while h > 0:
        h = max(0, h - step_ft - rng.randint(0, step_ft // 2))
        s(radio_alt=h, alt_agl=h, alt=2050 + h, ias=140, vs=-700, lon=apt_lon - 0.02 * h / 2600)
    s(on_ground=True, radio_alt=0, alt_agl=0, vs=-120, ias=135, gs=135, spoilers=0.9, reverser=80, throttle=0)
    for ias in (110, 80, 60, 40, 20, 8):
        s(ias=ias, gs=ias, vs=0, reverser=0 if ias < 60 else 80)
    return out, vr, dh


def t_callouts(rng):
    voice.log.clear(); SENT.clear()
    ofp = simbrief.summarize(demo.OFP)
    for k in ("origin", "destination", "alternate"):
        ofp[k]["decoded"] = wx.decode(ofp[k]["metar"])
    cp = callouts.Copilot()
    samples, vr, dh = _flight_samples(rng)
    cp.ctx.update(ofp=ofp, vspeeds={"v1": vr - 5, "vr": vr}, clearance={"T": "4521"})
    cp.profile = PROF
    copilot.reset()
    phases = []
    for d in samples:
        cp.update(d)
        ph = copilot.update(d, ofp)
        if not phases or phases[-1] != ph:
            phases.append(ph)
    said = [l["text"] for l in voice.log]
    need = ["Eighty knots", "V one", "Rotate", "Positive rate", "Twenty five hundred", "One thousand", "Five hundred", "Fifty", "Ten",
            "Spoilers deployed", "Reversers normal"]
    if dh:
        need += ["Hundred above", "Minimums"]
    for n in need:
        check(said.count(n) == 1, f"{n!r} said {said.count(n)} times (vr {vr}, dh {dh}). Said: {said}")
    order = [x for x in ("Eighty knots", "V one", "Rotate", "Positive rate", "One thousand", "Five hundred", "Fifty", "Ten") if x in said]
    check(order == sorted(order, key=said.index), f"callouts out of order: {order}")
    for bad in ("Bank angle, bank angle", "Sink rate", "Glideslope"):
        check(bad not in said, f"false warning {bad!r} in a normal flight: {said}")
    order_ref = copilot.PHASES
    idx = [order_ref.index(p) for p in phases if p in order_ref]
    check(idx == sorted(idx), f"phases went backwards: {phases}")


def t_sim_dropouts(rng):
    """Samples with missing values (the sim drops variables when loading, pausing, switching aircraft)."""
    cp = callouts.Copilot()
    cp.profile = PROF
    rec = logbook.Recorder()
    samples, _, _ = _flight_samples(rng)
    keys = list(samples[0])
    for d in samples:
        if rng.random() < .3:
            for k in rng.sample(keys, rng.randint(1, 6)):
                if k not in ("lat", "lon"):
                    d[k] = rng.choice([None, 0, -1, 1e9, float("nan")])
        cp.update(d)
        copilot.update(d, None)
        rec.update(d)


def t_sim_sampler(rng):
    class AQ:
        def get(self, v):
            r = rng.random()
            if v == "PLANE_LATITUDE":
                return rng.uniform(-90, 90)
            if r < .1: return None
            if r < .15: raise OSError("busy")
            if r < .2: return b"\x00garbage"
            return rng.uniform(-10, 10) if "HEADING" in v or "BANK" in v else rng.uniform(-5000, 50000)
    d = sim._sample(AQ())
    check(0 <= d["hdg"] < 360, f"heading {d['hdg']} out of range")
    for k in ("on_ground", "gear_down", "parking_brake"):
        check(isinstance(d[k], bool), f"{k} not a bool")


def t_logbook(rng, _hdr=[None]):
    # a runway somewhere random, any heading
    lat0, lon0 = rng.uniform(-60, 60), rng.uniform(-170, 170)
    hdg = rng.uniform(0, 360)
    length = rng.randint(5000, 13000)
    ftlat = 364000.0
    ftlon = ftlat * math.cos(math.radians(lat0))
    dx, dy = math.sin(math.radians(hdg)), math.cos(math.radians(hdg))
    he_lat, he_lon = lat0 + dy * length / ftlat, lon0 + dx * length / ftlon
    ident = f"{round(hdg / 10) % 36 or 36:02d}"
    opp = f"{(round(hdg / 10) + 18) % 36 or 36:02d}"
    csv = ('"id","airport_ref","airport_ident","length_ft","width_ft","surface","lighted","closed","le_ident","le_latitude_deg","le_longitude_deg",'
           '"le_elevation_ft","le_heading_degT","le_displaced_threshold_ft","he_ident","he_latitude_deg","he_longitude_deg","he_elevation_ft","he_heading_degT","he_displaced_threshold_ft"\n'
           f'1,1,"ZZZZ",{length},150,"ASP",1,0,"{ident}",{lat0},{lon0},100,{hdg:.1f},,"{opp}",{he_lat},{he_lon},100,{(hdg + 180) % 360:.1f},\n')
    d = os.path.join(HOME, "lb")
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    with open(os.path.join(d, "runways.csv"), "w") as f:
        f.write(csv)
    runways.PATH = os.path.join(d, "runways.csv"); runways._by_airport.clear()
    logbook.DIR = os.path.join(d, "logbook"); logbook.TRACK_EVERY = 0
    logbook.nearest_airport = lambda lat, lon, max_nm=8: "ZZZZ" if abs(lat - lat0) < 1 and abs(lon - lon0) < 1 else "KSAN"
    along, cross = rng.uniform(300, 3000), rng.uniform(-60, 60)
    rate = -rng.randint(40, 900)
    t_lat = lat0 + (dy * along - dx * cross) / ftlat
    t_lon = lon0 + (dx * along + dy * cross) / ftlon
    r = logbook.Recorder()
    r.ctx.update(callsign="N601GX", aircraft="Global Jet", stable=rng.random() < .8)

    def s(**k):
        b = dict(lat=32.7336, lon=-117.1897, alt=17, on_ground=False, ias=0, gs=0, vs=0, hdg=hdg, fuel_lbs=9800)
        b.update(k)
        r.update(b)
    s(on_ground=True); s(on_ground=True, ias=130, gs=130); s(ias=145, vs=1500, alt=100)
    s(lat=lat0 - dy * 0.05, lon=lon0 - dx * 0.05, alt=3000, vs=-700)
    s(lat=t_lat - dy * 0.0004, lon=t_lon - dx * 0.0004, alt=130, vs=rate, ias=138)
    s(lat=t_lat, lon=t_lon, alt=100, on_ground=True, vs=-10, ias=135, gs=135)
    s(lat=t_lat + dy * 0.004, lon=t_lon + dx * 0.004, alt=100, on_ground=True, ias=25, gs=25, fuel_lbs=5000)
    fl = logbook.list_flights()
    check(len(fl) == 1, f"{len(fl)} flights saved")
    land = fl[0]["landing"]
    check(land.get("runway") == ident, f"runway {land.get('runway')} != {ident} (hdg {hdg:.0f})")
    check(abs(land["tdz_ft"] - along) < max(60, along * .03), f"touchdown {land['tdz_ft']} ft, truth {along:.0f}")
    check(abs(land["centerline_ft"] - cross) < 8 or abs(land["centerline_ft"] + cross) < 8, f"centerline {land['centerline_ft']}, truth {cross:.1f}")
    check(land["rate_fpm"] == rate, f"rate {land['rate_fpm']} != {rate}")
    check(land["grade"] == logbook.grade(land)[0], "grade doesn't match the grading rules")
    f = logbook.get_flight(fl[0]["id"])
    check(f and f["landing"]["rate_fpm"] == rate, "can't read the flight back")
    logbook.delete_flight(fl[0]["id"])
    check(not logbook.list_flights(), "delete didn't delete")


def t_grade_monotonic(rng):
    base = {"tdz_ft": rng.randint(500, 3000), "centerline_ft": rng.uniform(0, 40), "stable": rng.random() < .7}
    r1, r2 = sorted([rng.randint(20, 1200), rng.randint(20, 1200)])
    order = ["A+", "A", "B", "C", "D", "F"]
    g1 = logbook.grade(dict(base, rate_fpm=-r1))[0]
    g2 = logbook.grade(dict(base, rate_fpm=-r2))[0]
    check(order.index(g1[:2] if g1.startswith("A+") else g1[0]) <= order.index(g2[:2] if g2.startswith("A+") else g2[0]) or r1 < 60,
          f"softer landing ({r1} fpm) graded worse ({g1}) than {r2} fpm ({g2})")


def t_assistant(rng):
    say = rng.choice(["Gear down.", "Flaps sixteen, checked.", "Your fuel is fine.", "Ünïcode ✈ ok", ""])
    cmds = rng.sample(["gear down", "flaps 16", "heading 270", "speed 180", "squawk 4521", "nonsense please"], rng.randint(0, 3))
    body = json.dumps({"say": say, "commands": cmds})
    raw = rng.choice([body, f"```json\n{body}\n```", f"Sure! {body}", "Just text, no JSON.", "{broken json", "", "{}", json.dumps({"say": None, "commands": "gear up"})])
    ai_ready, ai_chat = ai.ready, ai.chat
    ai.ready = lambda: {"assistant": True, "listener": True, "voice": True, "speech": True, "any": True, "all": True}
    ai.chat = lambda *a, **k: raw
    try:
        out = assistant.ask(rng.choice(["gear down please", "how's my fuel?", "", "x" * 3000]))
    finally:
        ai.ready, ai.chat = ai_ready, ai_chat
    check(isinstance(out, dict), f"ask returned {out!r}")
    check(isinstance(out.get("say", ""), str), f"say not text: {out}")


def t_voice_queue(rng):
    voice.settings["enabled"] = True
    try:
        with voice._q.mutex:
            voice._q.queue.clear()
        seq = []
        for i in range(rng.randint(1, 15)):
            p = rng.random() < .3
            voice.say(f"msg{i}", "warning" if p else "callout", priority=p)
            seq.append((p, f"msg{i}"))
        q = list(voice._q.queue)
        pri = [m for p, m in seq if p][::-1]
        check(q[:len(pri)] == pri, f"warnings not first: {q}")
        check(sorted(q) == sorted(m for _, m in seq), "lost messages")
    finally:
        with voice._q.mutex:
            voice._q.queue.clear()
        voice.settings["enabled"] = False


def t_diagnostics(rng):
    cfg = {"simbrief_user": rng.choice(["", "pilot1"]), "simbrief_id": rng.choice(["", "12345"]), "hoppie_logon": rng.choice(["", "ABC"]),
           "ptt_button": rng.choice([None, 0, 3]), "ptt_device": rng.choice(["", "Logitech X56"]), "ptt_mic": rng.choice([None, 1]),
           "voice_on": rng.choice([True, False]), "natural_voice": rng.choice([True, False])}
    mode = rng.choice(["offline", "ok", "bad"])

    class R:
        def __init__(self, text, js):
            self.text, self._js, self.status_code, self.ok = text, js, 200, True
        def json(self):
            if self._js is ValueError: raise ValueError("not json")
            return self._js
        def raise_for_status(self): pass
    import simbrief as sb
    orig = (sb.fetch_raw, diagnostics.requests.get, diagnostics.requests.post, vatsim.get_data)
    if mode == "ok":
        sb.fetch_raw = lambda u="", i="": demo.OFP
        diagnostics.requests.get = lambda *a, **k: R("", {"version": rng.choice(["0.6.0", "0.7.0", ""])})
        diagnostics.requests.post = lambda *a, **k: R(rng.choice(["ok", "error {illegal logon code}"]), {})
        vatsim.get_data = lambda max_age=15: demo.VATSIM if hasattr(demo, "VATSIM") else {"controllers": [], "pilots": []}
    elif mode == "bad":
        sb.fetch_raw = lambda u="", i="": (_ for _ in ()).throw(RuntimeError("SimBrief says: no flight plan"))
        diagnostics.requests.get = lambda *a, **k: R("<html>", ValueError)
        diagnostics.requests.post = lambda *a, **k: R("<html>502</html>", {})
        vatsim.get_data = lambda max_age=15: (_ for _ in ()).throw(ValueError("bad json"))
    try:
        r = diagnostics.run(cfg, rng.choice(["", "N601GX"]), demo=rng.random() < .2)
    finally:
        sb.fetch_raw, diagnostics.requests.get, diagnostics.requests.post, vatsim.get_data = orig
    check(r["overall"] in ("ok", "warn", "fail"), "bad overall")
    for x in r["results"]:
        check(x["status"] in ("ok", "warn", "fail", "off") and x["detail"], f"bad result {x}")
        if x["status"] in ("warn", "fail"):
            check(x["fix"] or x["id"] == "hoppie", f"no fix for {x}")


# ---- MSFS install and auto-start, in a fake Windows profile --------------------------------------------
OTHER_ADDON = """<Launch.Addon><Name>FSUIPC7</Name><Disabled>False</Disabled><Path>C:\\FSUIPC7\\FSUIPC7.exe</Path><CommandLine>-auto</CommandLine></Launch.Addon>"""


def t_msfs(rng):
    root = tempfile.mkdtemp(dir=HOME)
    local, roaming = os.path.join(root, "Local"), os.path.join(root, "Roaming")
    os.environ["LOCALAPPDATA"], os.environ["APPDATA"] = local, roaming
    store = os.path.join(local, "Packages", "Microsoft.Limitless_8wekyb3d8bbwe", "LocalCache")
    steam = os.path.join(roaming, "Microsoft Flight Simulator 2024")
    which = rng.choice(["store", "steam", "both", "none"])
    pkgs = os.path.join(root, rng.choice(["Packages", "MSFS Packages", "Pàckages ✈"]))
    dirs = [d for d, w in ((store, "store"), (steam, "steam")) if which in (w, "both")]
    states = {}
    for d in dirs:
        os.makedirs(d)
        with open(os.path.join(d, "UserCfg.opt"), "w", encoding="utf-8") as f:
            f.write(f'Version 1\n{{Graphics\n}}\nInstalledPackagesPath "{pkgs}"\n')
        os.makedirs(os.path.join(pkgs, "Community"), exist_ok=True)
        kind = rng.choice(["none", "empty", "other", "ours", "both", "bad", "cp1252", "bom"])
        states[d] = kind
        p = os.path.join(d, "exe.xml")
        doc = '<?xml version="1.0" encoding="{enc}"?>\n<SimBase.Document Type="Launch" version="1,0"><Descr>Launch</Descr><Filename>exe.xml</Filename>{body}</SimBase.Document>'
        ours = "<Launch.Addon><Name>SkyBrief</Name><Disabled>False</Disabled><Path>C:\\old\\SkyBrief.exe</Path></Launch.Addon>"
        if kind == "empty": open(p, "w", encoding="utf-8").write(doc.format(enc="utf-8", body=""))
        elif kind == "other": open(p, "w", encoding="utf-8").write(doc.format(enc="utf-8", body=OTHER_ADDON))
        elif kind == "ours": open(p, "w", encoding="utf-8").write(doc.format(enc="utf-8", body=ours))
        elif kind == "both": open(p, "w", encoding="utf-8").write(doc.format(enc="utf-8", body=OTHER_ADDON + ours + ours))
        elif kind == "bad": open(p, "w", encoding="utf-8").write("<SimBase.Document><Launch.Addon><Name>Broken")
        elif kind == "cp1252": open(p, "w", encoding="cp1252").write(doc.format(enc="Windows-1252", body=OTHER_ADDON.replace("FSUIPC7</Name>", "Añadido</Name>")))
        elif kind == "bom": open(p, "w", encoding="utf-8-sig").write(doc.format(enc="utf-8", body=OTHER_ADDON))
    before = {d: open(os.path.join(d, "exe.xml"), "rb").read() if os.path.exists(os.path.join(d, "exe.xml")) else None for d in dirs}
    try:
        st = msfs_setup.status()
        check(st["msfs_found"] == bool(dirs), f"msfs_found wrong for {which}")
        if not dirs:
            for fn in (msfs_setup.install, lambda: msfs_setup.autostart(True)):
                try:
                    fn(); raise AssertionError("no error without MSFS")
                except msfs_setup.SetupError:
                    pass
            return
        done = msfs_setup.install()
        efb = os.path.join(pkgs, "Community", "skybrief-efb")
        man = json.load(open(os.path.join(efb, "manifest.json"), encoding="utf-8"))
        check(man.get("title") and man.get("package_version"), f"manifest incomplete: {man}")
        lay = json.load(open(os.path.join(efb, "layout.json"), encoding="utf-8"))
        for e in lay["content"]:
            fp = os.path.join(efb, e["path"].replace("/", os.sep))
            check(os.path.isfile(fp) and os.path.getsize(fp) == e["size"], f"layout entry wrong: {e}")
        check("EFB app" in done, f"install returned {done}")
        msfs_setup.install()   # twice in a row is fine
        for enable in rng.sample([True, False, True, True, False], rng.randint(1, 5)) + [True, False]:
            bad = [d for d in dirs if states[d] == "bad"]
            try:
                msfs_setup.autostart(enable)
            except msfs_setup.SetupError:
                check(bad, "SetupError without a broken exe.xml")
                for d in bad:
                    check(open(os.path.join(d, "exe.xml"), "rb").read() == before[d], "broken exe.xml was changed")
                continue
            except ET.ParseError as e:
                raise AssertionError(f"broken exe.xml crashed auto-start instead of a clear message: {e}")
            for d in dirs:
                doc = ET.parse(os.path.join(d, "exe.xml")).getroot()
                names = [a.findtext("Name") for a in doc.findall("Launch.Addon")]
                check(names.count("SkyBrief") == (1 if enable else 0), f"{states[d]} exe.xml has {names.count('SkyBrief')} SkyBrief entries (enable={enable})")
                if states[d] in ("other", "both", "bom"):
                    check("FSUIPC7" in names, f"other add-on removed from exe.xml ({states[d]}): {names}")
                if states[d] == "cp1252":
                    check("Añadido" in names, f"non-English add-on name mangled: {names}")
            check(msfs_setup.autostart_enabled() == enable, "autostart_enabled() disagrees")
    finally:
        shutil.rmtree(root, ignore_errors=True)


# ---- the local web server: every endpoint, fuzzed --------------------------------------------------------
_APP = {}


def _client():
    if not _APP:
        import app
        app.state["demo"] = True
        demo.install(app.state, app.vatsim, app.sim, app.hoppie)
        app.app.config["TESTING"] = False
        app.app.config["PROPAGATE_EXCEPTIONS"] = False
        _APP["app"] = app
        _APP["c"] = app.app.test_client()
        _APP["routes"] = [(r.rule, sorted(r.methods - {"HEAD", "OPTIONS"})) for r in app.app.url_map.iter_rules() if r.rule.startswith("/api/")]
    return _APP["app"], _APP["c"], _APP["routes"]


SKIP_POST = {"/api/account/delete", "/api/logs/open"}


def _fuzz_value(rng, depth=0):
    r = rng.random()
    if depth > 2 or r < .25: return rng.choice(["", "x", "gear down", "KSAN", "../../etc/passwd", "<script>alert(1)</script>", "ü✈", "A" * 5000])
    if r < .45: return rng.choice([0, -1, 1, 3.5, 1e12, -1e12, True, False])
    if r < .55: return None
    if r < .75: return [_fuzz_value(rng, depth + 1) for _ in range(rng.randint(0, 3))]
    return {rng.choice(["text", "code", "id", "name", "user", "value", "enabled", "items"]): _fuzz_value(rng, depth + 1) for _ in range(rng.randint(0, 3))}


def t_api(rng):
    app, c, routes = _client()
    H = {"X-SkyBrief": "1"}
    for rule, methods in routes:
        for m in methods:
            path = re.sub(r"<[^>]+>", lambda _: rng.choice(["abc", "../../config", "0", "%2e%2e", "ü"]), rule)
            if m == "GET":
                r = c.get(path, headers=H)
            else:
                if rule in SKIP_POST:
                    continue
                body = _fuzz_value(rng) if rng.random() < .7 else {}
                if rule == "/api/settings":
                    k = rng.choice(list(app.DEFAULTS))
                    body = {k: _fuzz_value(rng)}
                raw = json.dumps(body) if rng.random() < .9 else rng.choice(["{not json", "", "null", "[]"])
                r = c.post(path, data=raw, content_type="application/json", headers=H)
            check(r.status_code < 500, f"{m} {path} -> {r.status_code}: {r.get_data(as_text=True)[:300]}")
            if r.status_code != 404:
                check(r.is_json or r.mimetype in ("text/html", "application/javascript"), f"{m} {path} returned {r.mimetype}")
    # after all that fuzzing the main screens must still work
    for p in ("/api/settings", "/api/ofp", "/api/sim", "/api/copilot", "/api/checklist", "/api/logbook", "/"):
        r = c.get(p, headers=H)
        check(r.status_code == 200, f"after fuzzing, {p} -> {r.status_code}: {r.get_data(as_text=True)[:300]}")


def t_security(rng):
    app, c, routes = _client()
    host = rng.choice(["127.0.0.1", "localhost", "[::1]", "evil.com", "127.0.0.1.evil.com", "localhost.attacker.net", "192.168.1.20", "10.0.0.5", "LOCALHOST"])
    lan = rng.random() < .5
    app.SERVE["lan"] = lan
    port = rng.choice(["", ":5180", ":80"])
    hdr = rng.choice([None, "1", "0", "true"])
    method = rng.choice(["GET", "POST"])
    rule = rng.choice([r for r, ms in routes if method in ms and r not in SKIP_POST and "<" not in r])
    headers = {"Host": host + port}
    if hdr is not None:
        headers["X-SkyBrief"] = hdr
    r = c.open(rule, method=method, headers=headers, data="{}", content_type="application/json")
    local = host.lower().strip("[]") in ("127.0.0.1", "localhost", "::1")
    ip = re.fullmatch(r"[0-9.]+", host) is not None
    allowed_host = local or (lan and ip)
    allowed = allowed_host and (method == "GET" or hdr == "1")
    app.SERVE["lan"] = False
    check((r.status_code != 403) == allowed, f"{method} {rule} Host={host}{port} lan={lan} header={hdr}: got {r.status_code}, allowed={allowed}")



# ---- VATSIM data and the live map, with a small fake VATSpy database -------------------------------------
def _fake_vatspy():
    import vatspy
    if getattr(vatspy, "_stress_ready", False):
        return
    os.makedirs(vatspy.DATA_DIR, exist_ok=True)
    with open(os.path.join(vatspy.DATA_DIR, "VATSpy.dat"), "w", encoding="utf-8") as f:
        f.write("[Countries]\nUnited States|K|Center\n[Airports]\n"
                "KSAN|San Diego Intl|32.7336|-117.1897|SAN|KZLA|0\nKLAS|Harry Reid Intl|36.0801|-115.1522|LAS|KZLA|0\n"
                "KLAX|Los Angeles Intl|33.9425|-118.4081|LAX|KZLA|0\nKONT|Ontario Intl|34.056|-117.6012|ONT|KZLA|0\n"
                "EGLL|London Heathrow|51.4775|-0.4614|LHR|EGTT|0\n"
                "[FIRs]\nKZLA|Los Angeles Center|LAX|KZLA\nKZOA|Oakland Center|OAK|KZOA\nEGTT|London Control|LON|EGTT\n[UIRs]\n")
    def box(i, x0, y0, x1, y1):
        return {"type": "Feature", "properties": {"id": i, "oceanic": "0"}, "geometry": {"type": "MultiPolygon",
                "coordinates": [[[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]]}}
    with open(os.path.join(vatspy.DATA_DIR, "Boundaries.geojson"), "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": [box("KZLA", -121, 32, -114, 37.5), box("KZOA", -125, 36, -119, 40),
                                                                 box("EGTT", -6, 50, 2, 55)]}, f)
    vatspy._failed_at[0] = 0
    vatspy._stress_ready = True


def _rand_vatsim(rng):
    cts = []
    for _ in range(rng.randint(0, 12)):
        cs = rng.choice(["SAN_GND", "SAN_TWR", "KSAN_DEL", "LAX_CTR", "LAX_N_CTR", "LAS_APP", "LAS_TWR", "OAK_CTR", "LON_S_CTR",
                         "ZZZ_TWR", "X", "SAN_OBS", "", "LAX_FSS", "EGLL_N_APP"])
        c = {"callsign": cs, "facility": rng.choice([0, 1, 2, 3, 4, 5, 6, 7, None]), "frequency": rng.choice(["118.300", "199.998", "", None]),
             "name": rng.choice(["Tower", "", None]), "text_atis": rng.choice([None, [], ["line"], "string not list"])}
        for k in rng.sample(list(c), rng.randint(0, 2)):
            if k != "callsign":
                c.pop(k)
        cts.append(c)
    pil = []
    for _ in range(rng.randint(0, 20)):
        p = {"callsign": rng.choice(["N601GX", "SWA2231", "DAL655", "ABC1"]) + str(rng.randint(0, 9)),
             "latitude": rng.uniform(30, 40), "longitude": rng.uniform(-122, -112), "heading": rng.randint(0, 359),
             "altitude": rng.randint(0, 45000), "groundspeed": rng.randint(0, 600),
             "flight_plan": rng.choice([None, {}, {"aircraft_short": "B738", "departure": "KSAN", "arrival": "KLAS"}])}
        if rng.random() < .1:
            p["latitude"] = None
        pil.append(p)
    me = rng.random() < .5
    if me:
        pil.append({"callsign": "N601GX", "latitude": 32.74, "longitude": -117.19, "heading": 270, "altitude": 17, "groundspeed": 0,
                    "transponder": "4521", "flight_plan": {"departure": "KSAN", "arrival": "KLAS"}})
    atis = [{"callsign": rng.choice(["KSAN_ATIS", "KLAS_ATIS", "BAD"]), "atis_code": rng.choice(["D", None, ""]), "text_atis": rng.choice([None, ["x"]])}
            for _ in range(rng.randint(0, 3))]
    return {"general": {"update_timestamp": "x"}, "controllers": cts, "pilots": pil, "atis": atis, "prefiles": []}, me


def t_vatsim(rng):
    _fake_vatspy()
    data, me = _rand_vatsim(rng)
    real_get = getattr(vatsim, "_real_get_data", None) or vatsim.get_data
    vatsim._real_get_data = real_get
    saved = vatsim.get_data
    vatsim.get_data = lambda max_age=15: data      # demo mode (from the endpoint test) may have swapped this
    try:
        _t_vatsim_body(rng, data, me)
    finally:
        vatsim.get_data = saved


def _t_vatsim_body(rng, data, me):
    raw = copy.deepcopy(demo.OFP)
    if rng.random() < .3:
        raw["alternate"] = rng.choice([{}, "", None])
    ofp = simbrief.summarize(raw)
    s = vatsim.summary(ofp, "N601GX")
    found = (s["own_flight"] or {}).get("status") == "connected"
    check(found == me, f"own flight found={found}, expected {me}")
    for sec in ("departure", "arrival"):
        check(isinstance(s[sec], (dict, list)), f"{sec} missing")
    radius = rng.choice([25, 50, 150, 400])
    m = vatsim.map_layers((32.73, -117.19), radius, "N601GX")
    for t in m["traffic"]:
        check(t["callsign"] != "N601GX", "own aircraft shown as traffic")
        check(vatsim._nm(32.73, -117.19, t["lat"], t["lon"]) <= radius + 0.01, "traffic outside the radius")
    json.dumps(m)   # the map must be sendable


def t_copilot_card(rng):
    ofp = simbrief.summarize(demo.OFP)
    for k in ("origin", "destination", "alternate"):
        ofp[k]["decoded"] = wx.decode(ofp[k]["metar"])
    copilot.reset()
    samples, _, _ = _flight_samples(rng)
    vat = rng.choice([None, {"departure": [], "arrival": [], "enroute": [], "own_flight": None}])
    clr = rng.choice([None, {}, {"T": "4521", "A": "7000", "F": "124.350", "C": "KLAS", "R": "PADRZ2"}])
    for d in samples[:: rng.randint(1, 4)]:
        st = copilot.status(d, rng.choice([ofp, None]), vat, clr)
        check(st["label"] and isinstance(st["next"], (dict, str, type(None))), f"bad status {st}")
        json.dumps(st)


def t_units(rng):
    import app
    o = simbrief.summarize(demo.OFP)
    orig = copy.deepcopy(o)
    path = [rng.choice(["kg", "lbs", "auto"]) for _ in range(rng.randint(1, 6))]
    cur = copy.deepcopy(o)
    for u in path:
        cur = app.convert_units(cur, u)
    back = app.convert_units(cur, "lbs")
    for g in ("fuel", "weights"):
        for k, v in orig[g].items():
            if k == "pax" or not isinstance(v, (int, float)):
                continue
            check(abs(back[g][k] - v) <= max(2, abs(v) * 0.002), f"{g}.{k}: {v} became {back[g][k]} after {path}")


def t_config(rng):
    import app
    p = app.CONFIG_PATH
    kind = rng.choice(["garbage", "half", "empty", "list", "wrongtypes", "good", "null", "binary"])
    good = {"simbrief_user": "pilot", "volume": 55, "voice_on": False, "ptt_button": 3, "callouts": {"80kt": False}}
    if kind == "garbage": txt = "{{{ not json"
    elif kind == "half": txt = json.dumps(good)[: rng.randint(1, 30)]
    elif kind == "empty": txt = ""
    elif kind == "list": txt = "[1, 2, 3]"
    elif kind == "null": txt = "null"
    elif kind == "binary": txt = None
    elif kind == "wrongtypes": txt = json.dumps({k: _fuzz_value(rng) for k in rng.sample(list(app.DEFAULTS), 8)})
    else: txt = json.dumps(good)
    if txt is None:
        open(p, "wb").write(bytes(rng.randint(0, 255) for _ in range(64)))
    else:
        open(p, "w", encoding="utf-8").write(txt)
    cfg = app.load_config()
    for k, dflt in app.DEFAULTS.items():
        ok, _ = app.clean_setting(k, cfg[k])
        check(ok, f"{kind}: setting {k}={cfg[k]!r} has the wrong type after loading")
    if kind == "good":
        check(cfg["simbrief_user"] == "pilot" and cfg["volume"] == 55 and cfg["voice_on"] is False, "good settings were lost")
    app.save_config(cfg)
    check(json.load(open(p, encoding="utf-8")) == cfg, "save didn't round-trip")
    check(not os.path.exists(p + ".tmp"), "temp file left behind")
    os.remove(p)


def t_updater(rng):
    import hashlib, zipfile
    root = tempfile.mkdtemp(dir=HOME)
    app_dir = os.path.join(root, "SkyBrief")
    os.makedirs(os.path.join(app_dir, "data"))
    open(os.path.join(app_dir, "app.py"), "w").write("OLD = 1\n")
    open(os.path.join(app_dir, "config.json"), "w").write('{"simbrief_user": "keep me"}')
    open(os.path.join(app_dir, "data", "flight.json"), "w").write("{}")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        pre = rng.choice(["", "SkyBrief-0.7.0/"])
        if rng.random() < .85:
            z.writestr(pre + "app.py", "NEW = 1\n")
        z.writestr(pre + "README.md", "new")
        z.writestr(pre + "config.json", '{"simbrief_user": "overwritten!"}')
    blob = buf.getvalue()
    kind = rng.choice(["same", "newer", "newer_badsum", "newer_corrupt", "not_json", "list", "missing", "older"])
    ver = {"same": account.VERSION, "older": "0.0.1"}.get(kind, "9.9.9")
    if kind == "newer_corrupt":
        blob = b"not a zip" * 10
    sha = hashlib.sha256(blob).hexdigest() if kind != "newer_badsum" else "0" * 64
    server = {"version": ver, "url": "https://x/update.zip", "sha256": sha}

    class R:
        def __init__(self, js=None, content=b""):
            self._js, self.content = js, content
        def json(self):
            if self._js is ValueError: raise ValueError("bad json")
            return self._js
    def fake_get(url, **k):
        if url.endswith("/api/update"):
            return R({"not_json": ValueError, "list": [1, 2], "missing": {}}.get(kind, server))
        return R(content=blob)
    restarted = []
    orig = (account.requests.get, account.HERE, os.execv, account.paths.FROZEN)
    account.requests.get, account.HERE = fake_get, app_dir
    os.execv = lambda *a: restarted.append(a)
    account.paths.FROZEN = False
    try:
        account.check_and_update()
    finally:
        account.requests.get, account.HERE, os.execv, account.paths.FROZEN = orig
    newer_ok = kind == "newer" and "NEW" in zipfile.ZipFile(io.BytesIO(blob)).read(
        [n for n in zipfile.ZipFile(io.BytesIO(blob)).namelist() if n.endswith("README.md")][0].replace("README.md", "app.py")).decode() \
        if kind == "newer" and any(n.endswith("app.py") for n in zipfile.ZipFile(io.BytesIO(blob)).namelist()) else False
    now = open(os.path.join(app_dir, "app.py")).read()
    check(json.load(open(os.path.join(app_dir, "config.json")))["simbrief_user"] == "keep me", f"{kind}: update overwrote your settings")
    check(os.path.exists(os.path.join(app_dir, "data", "flight.json")), f"{kind}: update deleted your data")
    if newer_ok:
        check(now == "NEW = 1\n" and restarted, f"{kind}: good update wasn't installed")
    else:
        check(now == "OLD = 1\n" and not restarted, f"{kind}: bad/no update changed files or restarted (app.py now {now!r})")
    shutil.rmtree(root, ignore_errors=True)


def t_logbook_vatsim(rng):
    r = logbook.Recorder()
    r.flight = {"id": "x", "t0": time.time(), "events": [], "track": [], "_flags": {}}
    r.atc = []
    data, me = _rand_vatsim(rng)
    own = vatsim.own_flight("N601GX", data)
    ctls = [vatsim._controller(c) for c in data["controllers"] if c.get("callsign")]
    for _ in range(rng.randint(1, 10)):
        r.vatsim_tick(own, ctls, [rng.choice(["118.300", "132.600", None, 199.998, ""]), rng.choice([None, "121.500"])])
    check(r.vatsim_seen == ((own or {}).get("status") == "connected"), "VATSIM connection not recorded correctly")


SYSTEMS = [
    ("metar", "Weather decoder (METAR)", t_metar),
    ("briefing", "SimBrief briefing (odd and missing plan data)", t_briefing),
    ("commands", "Copilot commands (spoken and typed)", t_commands),
    ("clearance", "Text clearance reader (PDC)", t_clearance),
    ("callsign", "ATC listener: is the call for us?", t_atc_callsign),
    ("readback", "ATC listener: readback check", t_readback),
    ("segmenter", "ATC listener: splitting radio audio", t_segmenter),
    ("hoppie", "Hoppie messages", t_hoppie),
    ("callouts", "Callouts and flight phases (whole flights)", t_callouts),
    ("dropouts", "Copilot and logbook with sim data dropouts", t_sim_dropouts),
    ("sampler", "Reading values from MSFS", t_sim_sampler),
    ("logbook", "Logbook: runway, touchdown point, grade", t_logbook),
    ("grades", "Landing grades are fair", t_grade_monotonic),
    ("checklist", "Checklist editing and saving", t_checklist),
    ("assistant", "Flight assistant replies", t_assistant),
    ("voicequeue", "Voice queue (warnings first)", t_voice_queue),
    ("diagnostics", "Check my setup", t_diagnostics),
    ("redact", "Bug report log cleaning", t_redact),
    ("updates", "Update version compare", t_update_version),
    ("msfs", "MSFS install and auto-start", t_msfs),
    ("api", "Every app endpoint, fuzzed", t_api),
    ("security", "Security (other sites and hosts)", t_security),
    ("vatsim", "VATSIM data and live map (messy data)", t_vatsim),
    ("card", "Copilot 'next step' card", t_copilot_card),
    ("units", "Fuel and weight units", t_units),
    ("config", "Settings file (damaged or wrong types)", t_config),
    ("updater", "Auto-update (bad downloads never install)", t_updater),
    ("lbvatsim", "Logbook VATSIM tracking", t_logbook_vatsim),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=90)
    ap.add_argument("--only", default="")
    ap.add_argument("--seed", type=int, default=None, help="run one seed (with --only) to replay a failure")
    ap.add_argument("--report", default="")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    only = set(filter(None, a.only.split(",")))
    results = []
    t_all = time.time()
    for key, name, fn in SYSTEMS:
        if only and key not in only:
            continue
        seeds = [a.seed] if a.seed is not None else [zlib.crc32(f"{key}:{i}".encode()) for i in range(a.runs)]
        fails, t0 = [], time.time()
        for seed in seeds:
            rng = random.Random(seed)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    fn(rng)
            except Exception as e:
                fails.append({"seed": seed, "error": f"{type(e).__name__}: {e}"[:600],
                              "trace": "".join(traceback.format_exception(type(e), e, e.__traceback__)[-3:])[-800:]})
        ok = len(seeds) - len(fails)
        results.append({"key": key, "name": name, "runs": len(seeds), "passed": ok, "seconds": round(time.time() - t0, 1), "failures": fails[:5],
                        "failed": len(fails)})
        mark = "PASS" if not fails else "FAIL"
        print(f"{mark}  {ok:>3}/{len(seeds)}  {name}  ({time.time() - t0:.1f}s)")
        for f in fails[:2]:
            print(f"        seed {f['seed']}: {f['error'][:300]}")
    total = sum(r["runs"] for r in results); passed = sum(r["passed"] for r in results)
    print(f"\n{passed}/{total} runs passed across {len(results)} systems in {time.time() - t_all:.0f}s")
    if a.json:
        json.dump(results, open(a.json, "w"), indent=1)
    if a.report:
        with open(a.report, "w", encoding="utf-8") as f:
            f.write(f"# SkyBrief stress test\n\n{passed}/{total} runs passed, {len(results)} systems, {a.runs} runs each.\n\n| System | Passed |\n|---|---|\n")
            for r in results:
                f.write(f"| {r['name']} | {r['passed']}/{r['runs']} |\n")
    shutil.rmtree(HOME, ignore_errors=True)
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
