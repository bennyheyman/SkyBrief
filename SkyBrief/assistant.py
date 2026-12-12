"""The SkyBrief assistant (uses your own AI keys): answers questions about your flight and turns natural speech into copilot commands.

It sees your briefing, where you are, the ATC online, your last clearance, the current checklist
and your past flights, and replies in a few words. If you ask it to do something ("grab the gear",
"run the before-start checklist"), it answers with copilot set phrases that commands.py carries out.
"""
import json
import os
import re
import threading
import time

import ai
import copilot

import paths

HIST_PATH = paths.data("assistant_history.json")
history = []          # [{"role", "content", "time"}]
ctx_provider = None   # set by app: function() -> dict of live context
_lock = threading.Lock()

PHRASES = """gear up | gear down | flaps <name or number> | heading <deg> | altitude <ft> | flight level <nnn> |
speed <kt> | vertical speed [minus] <fpm> | flight level change | arm approach | nav | autopilot on | autopilot off |
autothrottle on | autothrottle off | squawk <code> | tune com1|com2 standby|active <freq> | minimums <ft> |
altimeter <inHg or hPa> | altimeter standard | v1 <kt> vr <kt> v2 <kt>"""

SYSTEM = f"""You are the copilot in SkyBrief, a flight-simulator companion for Microsoft Flight Simulator 2024. You sit right seat.
Answer like a professional but friendly first officer: short, plain English, one to three sentences, no lists unless asked.
Use the CONTEXT JSON for facts about this flight; if something isn't in it, say you don't have it rather than guessing.
This is a simulator: never give real-world operational advice.

If the pilot asks you to do something you can do with these copilot commands, include them:
{PHRASES}
Only use a command when the pilot clearly asked for that action. Never invent frequencies, squawks or altitudes.

Reply with JSON only: {{"say": "<what you say out loud>", "commands": ["<set phrase>", ...]}}"""


def _load():
    if not history and os.path.exists(HIST_PATH):
        try:
            history.extend(json.load(open(HIST_PATH, encoding="utf-8"))[-30:])
        except Exception:
            pass


def _save():
    os.makedirs(os.path.dirname(HIST_PATH), exist_ok=True)
    json.dump(history[-30:], open(HIST_PATH, "w", encoding="utf-8"))


def past_flights_summary(limit=8):
    import logbook
    out = []
    for f in logbook.list_flights()[:limit]:
        l = f.get("landing") or {}
        out.append({"date": (f.get("takeoff_utc") or "")[:10], "route": f"{f.get('dep')}-{f.get('arr')}",
                    "aircraft": f.get("aircraft"), "minutes": f.get("minutes"),
                    "landing": f"{l.get('grade')} {l.get('rate_fpm')} fpm rwy {l.get('runway') or '?'}" if l else None})
    return out


def _parse(text):
    m = re.search(r"\{.*\}", text, re.S)
    if m:
        try:
            d = json.loads(m.group(0))
            return str(d.get("say", "")).strip(), [str(c) for c in d.get("commands", []) if c]
        except json.JSONDecodeError:
            pass
    return text.strip(), []


def ask(text, source="chat"):
    """Ask the assistant. Returns {"say", "commands": [results]} and carries out any commands."""
    import commands
    import voice
    _load()
    ctx = ctx_provider() if ctx_provider else {}
    ctx["past_flights"] = past_flights_summary()
    msgs = [{"role": h["role"], "content": h["content"]} for h in history[-12:]]
    msgs.append({"role": "user", "content": f"CONTEXT: {json.dumps(ctx, default=str)[:12000]}\n\nPILOT ({source}): {text}"})
    raw = ai.chat(SYSTEM, msgs, max_tokens=400)
    say, cmds = _parse(raw)
    results = [commands.handle(c, speak=False) for c in cmds[:5]]
    with _lock:
        history.append({"role": "user", "content": text, "time": time.strftime("%H:%M")})
        history.append({"role": "assistant", "content": json.dumps({"say": say, "commands": cmds}), "time": time.strftime("%H:%M")})
        _save()
    spoken = say
    done = [r["readback"] for r in results if r["ok"]]
    failed = [r["readback"] for r in results if not r["ok"]]
    if done and not say:
        spoken = ". ".join(done)
    if failed:
        spoken = (spoken + " " if spoken else "") + ". ".join(failed) + "."
    if source == "voice" and spoken:
        voice.say(spoken, "assistant")
    return {"say": say, "commands": results}


def chat_log():
    _load()
    out = []
    for h in history[-30:]:
        if h["role"] == "assistant":
            say, cmds = _parse(h["content"])
            out.append({"role": "assistant", "text": say, "commands": cmds, "time": h.get("time", "")})
        else:
            out.append({"role": "user", "text": h["content"], "time": h.get("time", "")})
    return out


def clear():
    history.clear()
    _save()


def build_context(ofp, sim_data, vat, clearance, checklist):
    """A compact snapshot of the flight for the assistant."""
    d = sim_data or {}
    o = ofp or {}
    phase = copilot._state["phase"]
    def apt(a):
        return {k: (a or {}).get(k) for k in ("icao", "name", "runway", "metar")}
    return {
        "flight": {"callsign": o.get("callsign"), "aircraft": (o.get("aircraft") or {}).get("name"),
                   "from": apt(o.get("origin")), "to": apt(o.get("destination")), "alternate": apt(o.get("alternate")),
                   "route": o.get("route"), "sid": o.get("sid"), "star": o.get("star"), "cruise": o.get("cruise_fl"),
                   "distance_nm": o.get("distance_nm"), "ete": o.get("ete"), "fuel": o.get("fuel"), "weights": o.get("weights"),
                   "units": o.get("units"), "isa_dev": o.get("isa_dev"), "avg_wind": o.get("avg_wind")} if o else None,
        "now": {"phase": copilot.LABEL.get(phase), "alt_ft": round(d.get("alt") or 0), "ias_kt": round(d.get("ias") or 0),
                "gs_kt": round(d.get("gs") or 0), "vs_fpm": round(d.get("vs") or 0), "heading": round(d.get("hdg") or 0),
                "fuel_lbs": round(d.get("fuel_lbs") or 0), "com1": d.get("com1"), "com2": d.get("com2"),
                "on_ground": d.get("on_ground")} if d else None,
        "atc": {k: v for k, v in (vat or {}).items() if k in ("departure", "enroute", "arrival", "alternate")},
        "last_clearance": clearance,
        "checklist": checklist,
        "utc": time.strftime("%H:%MZ", time.gmtime()),
    }
