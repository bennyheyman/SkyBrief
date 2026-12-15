"""SkyBrief: local server that powers the desktop window, the MSFS toolbar panel and the EFB app.

Run:  python app.py            (opens http://127.0.0.1:5180)
      python app.py --demo     (sample flight, no accounts needed)
"""
import logging
import argparse
import json
import os
import re
import sys
import threading
import time
import webbrowser

import requests

from flask import Flask, Response, jsonify, request, send_from_directory

import account
import ai
import local_stt
import assistant
import atc_listener
import callouts
import checklists
import commands
import copilot
import hoppie as hoppie_mod
import logbook
import ptt
import voice
import sim
import simbrief
import vatsim
import vatspy
import wx

import paths

HERE = paths.APP_DIR
CONFIG_PATH = paths.CONFIG
DEFAULTS = {"simbrief_user": "", "simbrief_id": "", "hoppie_logon": "", "callsign": "", "vatsim_cid": "",
            "traffic_radius_nm": 150, "chime": True, "read_aloud": False, "speak_briefing": False,
            "text_scale_desktop": 100, "text_scale_insim": 100, "voice": "", "volume": 80, "voice_on": True,
            "units": "auto", "transition_alt": 18000, "callouts": {},
            "ptt_device": "", "ptt_button": None, "ptt_mic": None,
            "cloud_url": account.DEFAULT_CLOUD, "auto_update": True,
            "anthropic_key": "", "openai_key": "", "ai_model_chat": "claude-haiku-5-5",
            "ai_model_stt": "whisper-1", "ai_model_tts": "tts-1",
            "ai_listener": True, "ai_listener_device": None, "ai_autofill": True, "radio_record": True,
            "natural_voice": True, "natural_voice_name": "onyx",
            "vp_device": "", "vp_button": None, "vp_key": "", "setup_done": False, "tour_done": False}

app = Flask(__name__, static_folder=paths.res("static"), static_url_path="/static")
SERVE = {"lan": False}


@app.before_request
def _guard():
    """Only this PC (or, with --lan, devices on your network by IP) may use SkyBrief, and only SkyBrief's own pages
    may change things. Web pages from other sites can't add the X-SkyBrief header without a CORS preflight, which
    SkyBrief never approves, so they can't send commands to your sim or change your settings."""
    h = (request.host or "").lower()
    if h.startswith("["):                       # IPv6: [::1] or [::1]:5180
        host = h[1:h.index("]")] if "]" in h else h[1:]
    else:
        host = h.rsplit(":", 1)[0] if h.count(":") == 1 else h
    local = host in ("127.0.0.1", "localhost", "::1")
    lan_ip = SERVE["lan"] and re.fullmatch(r"[0-9.]+", host) is not None
    if not (local or lan_ip):
        return err("Forbidden host", 403)
    if request.method not in ("GET", "HEAD") and request.headers.get("X-SkyBrief") != "1":
        return err("Forbidden", 403)


@app.after_request
def _headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "no-referrer")
    return resp
state = {"ofp": None, "demo": False, "vat": None, "vat_t": 0, "live_callsign": ""}
hoppie = hoppie_mod.Hoppie()


# --- settings ----------------------------------------------------------------
def clean_setting(k, v):
    """Check a setting against the type of its default. Returns (ok, value)."""
    if k not in DEFAULTS:
        return False, None
    d = DEFAULTS[k]
    if isinstance(d, bool):
        if isinstance(v, bool):
            return True, v
        if isinstance(v, str) and v.lower() in ("true", "false"):
            return True, v.lower() == "true"
        return False, None
    if isinstance(d, int) or d is None:
        if v is None and d is None:
            return True, None
        if isinstance(v, bool):
            return False, None
        try:
            if isinstance(v, (int, float)) or (isinstance(v, str) and v.strip()):
                f = float(v)
                if f == f and abs(f) < 1e9:
                    return True, int(f)
        except ValueError:
            pass
        return False, None
    if isinstance(d, str):
        return (True, v[:500]) if isinstance(v, str) else (False, None)
    if isinstance(d, dict):
        return (True, v) if isinstance(v, dict) else (False, None)
    return False, None


def load_config():
    """Settings from config.json. A damaged file is kept aside as config.json.broken and defaults are used,
    so SkyBrief always starts."""
    cfg = dict(DEFAULTS)
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                saved = json.load(f)
            if not isinstance(saved, dict):
                raise ValueError("not a settings object")
        except (ValueError, OSError):
            try:
                os.replace(CONFIG_PATH, CONFIG_PATH + ".broken")
            except OSError:
                pass
            return cfg
        for k, v in saved.items():
            ok, v2 = clean_setting(k, v)
            if ok:
                cfg[k] = v2
            elif k not in DEFAULTS:
                cfg[k] = v      # keep things a newer version may have saved
    return cfg


def save_config(cfg):
    """Write to a temp file first, then swap it in, so a crash mid-save can't leave a half-written file."""
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, CONFIG_PATH)


def _json():
    """The request body as a dict, whatever was sent."""
    b = request.get_json(force=True, silent=True)
    return b if isinstance(b, dict) else {}


def _str(b, k, default=""):
    v = b.get(k, default)
    return v if isinstance(v, str) else default


def _need(b, k):
    v = _str(b, k).strip()
    if not v:
        raise ValueError(f"Missing {k}")
    return v


config = load_config()


def callsign():
    """Your callsign: the one you typed in Settings, else the one you're actually connected with on VATSIM, else the plan's."""
    return config.get("callsign") or state["live_callsign"] or (state["ofp"] or {}).get("callsign", "")


def _sim_pos():
    d = sim.state.get("data") or {}
    if not sim.state.get("connected") or d.get("lat") is None or d.get("alt") is None:
        return None
    return (d["lat"], d["lon"], d["alt"])


def _learn_vatsim(me):
    """Once we've found you on VATSIM, remember the callsign you used and your VATSIM ID."""
    if not me or me.get("status") != "connected":
        return me
    live = str(me.get("callsign") or "").upper()
    if live and live != state["live_callsign"]:
        state["live_callsign"] = live
        logging.info("Found you on VATSIM as %s (matched by %s)", live, me.get("matched_by"))
    cid = str(me.get("cid") or "")
    if cid and cid.isdigit() and config.get("vatsim_cid") != cid:
        config["vatsim_cid"] = cid
        save_config(config)
    plan = (state["ofp"] or {}).get("callsign", "")
    if plan and live and plan.upper() != live:
        me["plan_callsign"] = plan
    return me


def _own_flight(data):
    return _learn_vatsim(vatsim.own_flight(callsign(), data, config.get("vatsim_cid"), _sim_pos()))


def _vatsim_summary(ofp):
    s = vatsim.summary(ofp, callsign(), config.get("vatsim_cid"), _sim_pos())
    _learn_vatsim(s.get("own_flight"))
    return s


def _apply_hoppie():
    hoppie.logon = config.get("hoppie_logon", "")
    hoppie.callsign = callsign()


def _apply_ai():
    ai.keys.update(anthropic=(config.get("anthropic_key") or "").strip(), openai=(config.get("openai_key") or "").strip())
    local_stt.load_in_background()
    ai.models.update(chat=config.get("ai_model_chat") or "claude-haiku-5-5", stt=config.get("ai_model_stt") or "whisper-1",
                     tts=config.get("ai_model_tts") or "tts-1")


def _apply_copilot():
    _apply_ai()
    voice.settings.update(voice=config.get("voice", ""), volume=int(config.get("volume", 80)),
                          enabled=bool(config.get("voice_on", True)))
    callouts.pilot.cfg = {**callouts.DEFAULTS, **(config.get("callouts") or {})}
    callouts.pilot.ctx["transition_alt"] = int(config.get("transition_alt") or 18000)
    ptt.settings.update(device=config.get("ptt_device", ""), button=config.get("ptt_button"),
                        mic=config.get("ptt_mic"), vp_device=config.get("vp_device", ""),
                        vp_button=config.get("vp_button"), vp_key=config.get("vp_key", ""))
    voice.settings.update(natural=bool(config.get("natural_voice", True)),
                          natural_voice=config.get("natural_voice_name") or "onyx")
    atc_listener.settings.update(enabled=bool(config.get("ai_listener", True)),
                                 device=config.get("ai_listener_device"), autofill=bool(config.get("ai_autofill", True)),
                                 record=bool(config.get("radio_record", True)))


def _latest_clearance():
    for m in reversed(hoppie.inbox):
        if m["dir"] == "in":
            c = copilot.parse_clearance(m["text"])
            if c:
                return c
    return None


def _on_sim_sample(d):
    """Runs with every sim sample, before the callouts: keeps the copilot's context fresh."""
    title = sim.state.get("aircraft", "")
    if title != callouts.pilot.ctx.get("aircraft"):
        callouts.pilot.ctx["aircraft"] = title
        callouts.pilot.profile = callouts.profile_for(title)
    callouts.pilot.ctx["clearance"] = _latest_clearance()
    logbook.recorder.ctx.update(ofp=state["ofp"], callsign=callsign(), aircraft=title)
    cs = callsign()
    if cs != atc_listener.ctx["callsign"] or (state["ofp"] and not atc_listener.ctx["fixes"]):
        m = re.match(r"^([A-Z]{3})(\d+[A-Z]*)$", cs or "")
        tel = f"{atc_listener.AIRLINES[m.group(1)]} {m.group(2)}" if m and m.group(1) in atc_listener.AIRLINES else ""
        fixes = [p["ident"] for p in (state["ofp"] or {}).get("route_points", [])]
        atc_listener.ctx.update(callsign=cs, telephony=tel, fixes=fixes)


def _assistant_context():
    cl = checklists.current(*_aircraft_ids())
    cur = [l["name"] for l in cl.get("lists", []) if l["phase"] == cl.get("phase")] if cl.get("checklist") else []
    return assistant.build_context(state["ofp"], sim.state.get("data"), state["vat"], _latest_clearance(),
                                   {"aircraft": (cl.get("checklist") or {}).get("aircraft"), "current_lists": cur})


def _on_copilot_speech(text, wav, seconds):
    """Copilot push-to-talk: set phrases run offline; with your AI keys, anything else goes to the assistant."""
    r = commands.parse(text, sim.state.get("data") or {}, callouts.pilot.profile) if text else None
    if r and r.ok:
        commands.handle(text)
        return
    if ai.ready()["speech"]:
        try:
            full = ai.transcribe(wav, seconds, "Pilot talking to their copilot in a flight simulator.")
            if full.strip():
                ptt.status["last_heard"] = full
                assistant.ask(full, "voice")
                return
        except Exception as e:
            print("assistant error:", e)
    voice.say("Say again?", "readback")


def _logbook_watchdog():
    """A flight that stops without a landing (sim closed, or quit to the menu mid-air) is saved as Incomplete
    after a minute, instead of being lost."""
    gone = None
    while True:
        time.sleep(10)
        if logbook.recorder.flight and not sim.state.get("connected"):
            gone = gone or time.time()
            if time.time() - gone > 60:
                f = logbook.recorder.abort("The flight ended before landing (the sim closed or the flight was quit).")
                if f:
                    logging.info("Saved flight %s as incomplete", f["id"])
                gone = None
        else:
            gone = None


def _vatsim_logbook_loop():
    """Once a minute during a flight: note whether you're on VATSIM and which ATC you've tuned."""
    while True:
        time.sleep(60)
        if not logbook.recorder.flight:
            continue
        try:
            data = vatsim.get_data()
            d = sim.state.get("data") or {}
            logbook.recorder.vatsim_tick(_own_flight(data),
                                         [vatsim._controller(c) for c in data.get("controllers", [])],
                                         [d.get("com1"), d.get("com2")])
        except Exception:
            logging.warning("VATSIM logbook update failed", exc_info=True)
            pass


_SERVICE_NAMES = {"simbrief.com": "SimBrief", "vatsim.net": "VATSIM", "hoppie.nl": "Hoppie's ACARS",
                  "anthropic.com": "Anthropic", "openai.com": "OpenAI", "githubusercontent.com": "the map data server"}


def friendly(e):
    """Turns network errors into something a pilot can act on."""
    import requests
    if isinstance(e, requests.exceptions.RequestException):
        url = getattr(getattr(e, "request", None), "url", "") or str(e)
        name = next((n for host, n in _SERVICE_NAMES.items() if host in url), None)
        if name is None:
            m = re.search(r"host='([^']+)'", str(e))
            name = m.group(1) if m else "the internet"
            if account.cloud_url and account.cloud_url.split("//")[-1] in str(e):
                name = "SkyBrief's website"
        if isinstance(e, requests.exceptions.Timeout):
            return f"{name} took too long to answer. Try again in a moment."
        return f"Couldn't reach {name}. Check your internet connection and try again."
    return str(e)


def err(msg, code=400):
    print("error:", repr(msg) if isinstance(msg, Exception) else msg)
    return jsonify({"error": friendly(msg) if isinstance(msg, Exception) else str(msg)}), code


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.post("/api/window/show")
def window_show():
    import desktop
    return jsonify(ok=desktop.show())


@app.post("/api/client-error")
def client_error():
    """Errors from the page itself, mostly from inside MSFS (EFB / toolbar), so they end up in SkyBrief's log."""
    b = _json()
    logging.warning("Page error (%s): %s | %s", _str(b, "url")[:200], _str(b, "message")[:1000], _str(b, "agent")[:200])
    return jsonify({"ok": True})


@app.get("/api/ping")
def ping():
    """Lets the MSFS toolbar panel and EFB app check that SkyBrief is running."""
    r = jsonify({"ok": True, "app": "SkyBrief"})
    r.headers["Access-Control-Allow-Origin"] = "*"
    return r


@app.get("/api/settings")
def get_settings():
    safe = dict(config)
    safe["hoppie_logon"] = "set" if config.get("hoppie_logon") else ""  # never send secrets back out
    for k in ("anthropic_key", "openai_key"):
        safe[k] = "set" if config.get(k) else ""
        safe[k + "_problem"] = key_problem(k, config.get(k))
    safe["demo"] = state["demo"]
    return jsonify(safe)


def key_problem(name, key):
    """A quick sanity check so a key cut off while pasting gets caught when you save it, not mid-flight."""
    key = (key or "").strip()
    if not key:
        return ""
    if name == "anthropic_key":
        if not key.startswith("sk-ant-"):
            return "That doesn't look like an Anthropic key. They start with sk-ant-."
        if len(key) < 80:
            return (f"That Anthropic key looks cut off: it's {len(key)} characters, but a full key is about 100. "
                    "Create a new key in the Anthropic console and use its Copy button, then paste it here.")
    if name == "openai_key":
        if not key.startswith("sk-"):
            return "That doesn't look like an OpenAI key. They start with sk-."
        if len(key) < 40:
            return f"That OpenAI key looks cut off: it's only {len(key)} characters. Copy it again with the Copy button."
    return ""


@app.post("/api/settings")
def set_settings():
    body = _json()
    for k in ("anthropic_key", "openai_key"):
        if isinstance(body.get(k), str) and body[k] != "set":
            body[k] = "".join(body[k].split())          # pasted keys often pick up spaces or line breaks
            problem = key_problem(k, body[k])
            if problem:
                return err(problem, 400)
    for k in DEFAULTS:
        if k in body and not (k in ("hoppie_logon", "anthropic_key", "openai_key") and body[k] == "set"):
            ok, v = clean_setting(k, body[k])
            if ok:
                config[k] = v
    save_config(config)
    _apply_hoppie()
    _apply_copilot()
    if "units" in body:
        state["ofp"] = None  # reload with the new units
    return get_settings()


# --- briefing ------------------------------------------------------------------
def _load_ofp(force=False):
    if state["ofp"] is None or force:
        if state["demo"]:
            import demo
            raw = demo.OFP
        else:
            raw = simbrief.fetch_raw(config.get("simbrief_user"), config.get("simbrief_id"))
        ofp = simbrief.summarize(raw)
        for key in ("origin", "destination", "alternate"):
            ofp[key]["decoded"] = wx.decode(ofp[key]["metar"])
        ofp = convert_units(ofp, config.get("units", "auto"))
        ofp["briefing_text"] = simbrief.briefing_text(ofp)
        state["ofp"] = ofp
        callouts.pilot.ctx["ofp"] = ofp
        _apply_hoppie()
    return state["ofp"]


def convert_units(ofp, want):
    """Show fuel and weights in lbs or kg, whatever the SimBrief plan used."""
    have = "kg" if str(ofp.get("units", "lbs")).lower().startswith("kg") else "lbs"
    if want not in ("lbs", "kg") or want == have:
        return ofp
    k = 2.20462 if want == "lbs" else 1 / 2.20462
    for group in ("fuel", "weights"):
        for key, v in ofp[group].items():
            if key != "pax":
                ofp[group][key] = int(round(v * k))
    ofp["units"] = want
    return ofp


@app.get("/api/ofp")
def get_ofp():
    try:
        return jsonify(_load_ofp(force=request.args.get("refresh") == "1"))
    except Exception as e:
        return err(e)


# --- VATSIM ----------------------------------------------------------------------
@app.get("/api/vatsim")
def get_vatsim():
    try:
        return jsonify(_vatsim_summary(_load_ofp()))
    except Exception as e:
        return err(e)


@app.get("/api/vatsim/me")
def get_vatsim_me():
    """Just "am I on VATSIM?", which works even before a SimBrief plan has loaded."""
    try:
        return jsonify({"own_flight": _own_flight(vatsim.get_data())})
    except Exception as e:
        return err(e)


# --- radio playback -------------------------------------------------------------
@app.get("/api/radio")
def radio_list():
    return jsonify({"recordings": atc_listener.list_recordings()[::-1], "record": atc_listener.settings["record"],
                    "state": atc_listener.status["state"], "error": atc_listener.status["error"],
                    "keep_minutes": atc_listener.KEEP_SECONDS // 60})


@app.get("/api/radio/<int:rid>.wav")
def radio_audio(rid):
    rec = atc_listener.get_recording(rid)
    if not rec:
        return jsonify({"error": "That recording is gone (SkyBrief keeps the last 30 minutes)."}), 404
    return Response(rec["wav"], mimetype="audio/wav", headers={"Cache-Control": "no-store"})


@app.post("/api/radio/play")
def radio_play():
    """Replay on this PC. Body: {"id": n} or {"last": "to_me" | "radio" | "you"}. Answers here:false
    when there's no audio player, so the screen plays it itself."""
    b = _json()
    if isinstance(b.get("id"), int):
        rec = atc_listener.get_recording(b["id"])
    else:
        last = _str(b, "last") or "to_me"
        rec = (atc_listener.get_recording(kind="radio", to_us=True) if last == "to_me" else None) \
            or atc_listener.get_recording(kind="you" if last == "you" else "radio")
    if not rec:
        return jsonify({"ok": False, "error": "Nothing recorded yet."}), 404
    return jsonify({"ok": True, "id": rec["id"], "here": atc_listener.play(rec)})


@app.post("/api/radio/clear")
def radio_clear():
    atc_listener.clear_recordings()
    return jsonify({"ok": True})


@app.get("/api/map")
def get_map():
    try:
        center = None
        d = sim.state.get("data") or {}
        if d.get("lat") is not None:
            center = (d["lat"], d["lon"])
        elif state["ofp"]:
            o = state["ofp"]["origin"]
            center = (o["lat"], o["lon"])
        if request.args.get("lat"):
            center = (float(request.args["lat"]), float(request.args["lon"]))
        return jsonify(vatsim.map_layers(center, int(config.get("traffic_radius_nm", 150)), callsign(),
                                         fresh=request.args.get("fresh") == "1"))
    except Exception as e:
        return err(e)


@app.get("/api/sectors")
def get_sectors():
    """All center outlines, drawn faintly as the map background."""
    if not vatspy.available():
        return jsonify({"type": "FeatureCollection", "features": [], "error": "Airspace outlines aren't downloaded yet. Check your internet connection."})
    feats = [{"type": "Feature", "geometry": f["geometry"], "properties": {"id": k}}
             for k, f in vatspy.boundaries.items()]
    return jsonify({"type": "FeatureCollection", "features": feats})


# --- Hoppie ACARS ---------------------------------------------------------------
def _hoppie_call(fn):
    try:
        _apply_hoppie()
        return jsonify(fn())
    except Exception as e:
        return err(e)


@app.post("/api/acars/pdc")
def acars_pdc():
    b = _json()
    o = _load_ofp()
    return _hoppie_call(lambda: hoppie.request_pdc(
        _need(b, "station"), o["aircraft"]["type"], o["origin"]["icao"], o["destination"]["icao"],
        _str(b, "stand"), _str(b, "atis")))


@app.post("/api/acars/telex")
def acars_telex():
    b = _json()
    return _hoppie_call(lambda: hoppie.telex(_need(b, "to"), _need(b, "text")))


@app.post("/api/acars/logon")
def acars_logon():
    b = _json()
    return _hoppie_call(lambda: hoppie.cpdlc_logon(_need(b, "station")))


@app.post("/api/acars/reply")
def acars_reply():
    b = _json()
    return _hoppie_call(lambda: hoppie.cpdlc_send(_need(b, "station"), _need(b, "text"), _str(b, "reply_to"), "N"))


@app.post("/api/acars/ping")
def acars_ping():
    b = _json()
    return _hoppie_call(lambda: {"online": hoppie.online_stations(b.get("stations", []))})


@app.get("/api/acars/inbox")
def acars_inbox():
    return jsonify({"messages": hoppie.inbox, "error": hoppie.last_error})


# --- copilot -------------------------------------------------------------------------
@app.get("/api/copilot")
def get_copilot():
    import time as _t
    try:
        ofp = _load_ofp()
    except Exception:
        ofp = None
    if ofp and _t.time() - state["vat_t"] > 30:
        try:
            state["vat"] = _vatsim_summary(ofp)
        except Exception:
            pass
        state["vat_t"] = _t.time()
    out = copilot.status(sim.state.get("data"), ofp, state["vat"], _latest_clearance())
    out["log"] = voice.log[-30:]
    out["ptt"] = ptt.status
    out["profile"] = callouts.pilot.profile.get("name")
    out["vspeeds"] = callouts.pilot.ctx["vspeeds"]
    out["minimums"] = callouts.pilot.ctx["min_override"]
    return jsonify(out)


@app.get("/api/copilot/options")
def copilot_options():
    return jsonify({"callouts": callouts.pilot.cfg, "voices": voice.voices(), "voice": voice.status(),
                    "joysticks": ptt.list_devices(), "mics": ptt.list_mics(), "ptt": ptt.status})


@app.post("/api/copilot/command")
def copilot_command():
    b = _json()
    return jsonify(commands.handle(_str(b, "text")))


@app.post("/api/copilot/test-voice")
def copilot_test_voice():
    return jsonify(voice.say("Copilot voice check. One, two, three.", "readback"))


@app.post("/api/ptt/bind")
def ptt_bind():
    b = _json()
    ptt.start_binding("vpilot" if b.get("which") == "vpilot" else "copilot")
    return jsonify(ptt.status)


@app.get("/api/ptt")
def ptt_status():
    changed = False
    for ck, pk in (("ptt_device", "device"), ("ptt_button", "button"), ("vp_device", "vp_device"),
                   ("vp_button", "vp_button"), ("vp_key", "vp_key")):
        if config.get(ck) != ptt.settings.get(pk):
            config[ck] = ptt.settings.get(pk)
            changed = True
    if changed:
        save_config(config)
    return jsonify(ptt.status)


# --- checklists -------------------------------------------------------------------------
def _aircraft_ids():
    return sim.state.get("aircraft", ""), ((state["ofp"] or {}).get("aircraft") or {}).get("type", "")


@app.get("/api/checklist")
def get_checklist():
    return jsonify(checklists.current(*_aircraft_ids()))


@app.post("/api/checklist/tick")
def checklist_tick():
    b = _json()
    try:
        checklists.tick(_need(b, "id"), int(b.get("list")), int(b.get("item")), bool(b.get("done")))
    except (TypeError, ValueError) as e:
        return err(e if isinstance(e, ValueError) and "Missing" in str(e) else "Bad checklist item")
    return jsonify({"ok": True})


@app.post("/api/checklist/reset")
def checklist_reset():
    checklists.reset_ticks()
    return jsonify({"ok": True})


@app.get("/api/checklist/<cid>/text")
def checklist_text(cid):
    try:
        return jsonify({"text": checklists.to_text(cid)})
    except KeyError:
        return err("No such checklist", 404)


@app.post("/api/checklist/<cid>/text")
def checklist_save(cid):
    b = _json()
    try:
        title, typ = _aircraft_ids()
        match = b.get("match") if isinstance(b.get("match"), list) else [title, typ]
        match = [m for m in match if isinstance(m, str) and m]
        checklists.save_text(cid, _str(b, "text"), _str(b, "aircraft") or None, match)
        return jsonify({"ok": True})
    except ValueError as e:
        return err(e)


@app.post("/api/checklist/<cid>/revert")
def checklist_revert(cid):
    checklists.revert(cid)
    return jsonify({"ok": True})


# --- AI features (your keys) -------------------------------------------------------------------------------
@app.get("/api/ai")
def ai_status():
    return jsonify({"has_ai": ai.ready()["any"], "ready": ai.ready(), "usage": ai.usage, "listener": atc_listener.status, "listener_on": atc_listener.settings["enabled"],
                    "atc_log": atc_listener.log[-40:], "chat": assistant.chat_log(), "voice_error": voice.status()["error"]})


@app.get("/api/ai/options")
def ai_options():
    return jsonify({"outputs": atc_listener.list_outputs(), "voices": voice.NATURAL_VOICES})


@app.post("/api/assistant")
def assistant_ask():
    b = _json()
    if not ai.ready()["assistant"]:
        return err("Add your Anthropic API key in Settings → AI features to use the assistant.", 400)
    try:
        return jsonify(assistant.ask(_str(b, "text"), "chat"))
    except Exception as e:
        return err(e)


@app.post("/api/ai/test")
def ai_test():
    return jsonify(ai.test_keys())


@app.post("/api/assistant/clear")
def assistant_clear():
    assistant.clear()
    return jsonify({"ok": True})


# --- account -----------------------------------------------------------------------------
@app.get("/api/account")
def account_status():
    st = account.status()
    st["demo"] = state["demo"]
    st["cloud_url"] = account.cloud_url
    return jsonify(st)


def _account_call(fn):
    try:
        out = fn()
        st = account.status()
        st["demo"] = state["demo"]
        if isinstance(out, dict):
            st.update(out)
        return jsonify(st)
    except Exception as e:
        return err(e)


@app.post("/api/account/signin")
def account_signin():
    b = _json()
    return _account_call(lambda: account.sign_in(b.get("email", ""), b.get("password", "")))


@app.post("/api/account/signin-browser")
def account_signin_browser():
    return _account_call(lambda: {"url": account.sign_in_browser()})


@app.post("/api/account/signout")
def account_signout():
    return _account_call(account.sign_out)


@app.post("/api/account/refresh")
def account_refresh():
    return _account_call(lambda: {"synced": account.sync_logbook()})


@app.post("/api/bug")
def bug_report():
    b = _json()
    try:
        return jsonify(account.report_bug(_str(b, "text")))
    except Exception as e:
        return err(e)


@app.post("/api/check")
def setup_check():
    import diagnostics
    r = diagnostics.run(config, callsign(), state["demo"])
    logging.info("Setup check: %s", "; ".join(f"{x['name']}={x['status']}" for x in r["results"]))
    return jsonify(r)


@app.post("/api/logs/open")
def logs_open():
    """Open the folder with skybrief.log in Explorer (Windows)."""
    try:
        os.startfile(paths.DATA)  # noqa: only exists on Windows
        return jsonify(ok=True)
    except AttributeError:
        return jsonify(ok=False, path=paths.DATA)
    except Exception as e:
        return err(e)


@app.post("/api/checklist/import")
def checklist_import():
    b = _json()
    try:
        c = account.checklist_download(_str(b, "code"))
        lines = []
        for lst in c["lists"]:
            lines.append(f"## {lst['name']} | {lst['phase']}")
            lines += [f"{a} - {s_}" for a, s_ in lst["items"]]
        checklists.save_text("lib_" + c["id"], "\n".join(lines), c["aircraft"], c.get("match") or [])
        return jsonify({"ok": True, "aircraft": c["aircraft"]})
    except Exception as e:
        return err(e)


@app.post("/api/checklist/<cid>/share")
def checklist_share(cid):
    try:
        c = checklists.all_checklists()[cid]
        r = account.checklist_share(c["aircraft"], c.get("match", []), c["lists"])
        return jsonify({"ok": True, "code": r["id"]})
    except KeyError:
        return err("No such checklist", 404)
    except Exception as e:
        return err(e)


# --- inside MSFS (panel, EFB, auto-start) ---------------------------------------------------
@app.get("/api/msfs")
def msfs_status():
    import msfs_setup
    try:
        return jsonify(msfs_setup.status())
    except Exception as e:
        return err(e)


@app.post("/api/simbrief/test")
def simbrief_test():
    b = _json()
    try:
        o = simbrief.summarize(simbrief.fetch_raw(b.get("user", ""), b.get("id", "")))
        return jsonify({"ok": True, "flight": f"{o['callsign']}: {o['origin']['icao']} to {o['destination']['icao']} in a {o['aircraft']['type']}"})
    except Exception as e:
        return err(e)


@app.post("/api/msfs/install")
def msfs_install():
    import msfs_setup
    try:
        return jsonify({"installed": msfs_setup.install(), **msfs_setup.status()})
    except Exception as e:
        return err(e)


@app.post("/api/msfs/autostart")
def msfs_autostart():
    import msfs_setup
    b = _json()
    try:
        msfs_setup.autostart(bool(b.get("on")))
        return jsonify(msfs_setup.status())
    except Exception as e:
        return err(e)


# --- logbook ---------------------------------------------------------------------------
@app.get("/api/logbook")
def get_logbook():
    return jsonify({"flights": logbook.list_flights(), "recording": bool(logbook.recorder.flight)})


@app.get("/api/logbook/<fid>")
def get_logbook_flight(fid):
    try:
        return jsonify(logbook.get_flight(fid))
    except FileNotFoundError:
        return err("Flight not found", 404)


@app.post("/api/logbook/<fid>")
def edit_logbook_flight(fid):
    b = _json()
    try:
        f = logbook.update_flight(fid, b.get("status") if isinstance(b.get("status"), str) else None,
                                  b.get("remarks") if isinstance(b.get("remarks"), str) else None)
        return jsonify(f)
    except FileNotFoundError:
        return err("Flight not found", 404)
    except ValueError as e:
        return err(str(e), 400)


@app.delete("/api/logbook/<fid>")
def delete_logbook_flight(fid):
    logbook.delete_flight(fid)
    return jsonify({"ok": True})


# --- sim ---------------------------------------------------------------------------
@app.get("/api/sim")
def get_sim():
    return jsonify(sim.state)


def _setup_log():
    """Keep a log in data/skybrief.log; the bug report button attaches the end of it."""
    import logging
    path = paths.data("skybrief.log")
    if os.path.exists(path) and os.path.getsize(path) > 2_000_000:
        os.replace(path, path + ".old")
    logging.basicConfig(filename=path, level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    class Tee:
        """Copies print output to the log. Safe when there is no console (installed app has none)."""
        encoding = "utf-8"

        def __init__(self, stream):
            self.stream = stream
            self.busy = False

        def write(self, s):
            if s.strip() and not self.busy:
                self.busy = True
                try:
                    logging.info(s.rstrip())
                finally:
                    self.busy = False
            if self.stream:
                try:
                    self.stream.write(s)
                except Exception:
                    pass
            return len(s)

        def flush(self):
            if self.stream:
                try:
                    self.stream.flush()
                except Exception:
                    pass

        def isatty(self):
            return False

        def fileno(self):
            if self.stream:
                return self.stream.fileno()
            raise OSError("no console")

    def crashed(kind, exc_type, exc, tb):
        import traceback
        logging.error("Unexpected error in %s:\n%s", kind, "".join(traceback.format_exception(exc_type, exc, tb)))

    sys.excepthook = lambda t, e, tb: crashed("main", t, e, tb)
    threading.excepthook = lambda a: crashed(getattr(a.thread, "name", "thread"), a.exc_type, a.exc_value, a.exc_traceback)
    logging.info("SkyBrief %s starting (%s, Python %s)", account.VERSION, "installed" if paths.FROZEN else "source", sys.version.split()[0])
    sys.stdout, sys.stderr = Tee(sys.stdout), Tee(sys.stderr)


def _account_loop():
    """If you're signed in, sends any unsynced flights to your account now and then."""
    while True:
        account.sync_logbook()
        time.sleep(1800)


def _already_running(port):
    """If SkyBrief is already running, just open it instead of starting a second copy."""
    import requests
    try:
        return requests.get(f"http://127.0.0.1:{port}/api/ping", timeout=1.5).json().get("app") == "SkyBrief"
    except Exception:
        return False


def _serve(host, port):
    try:
        from waitress import serve
        serve(app, host=host, port=port, threads=12, ident="SkyBrief")
    except ImportError:
        app.run(host=host, port=port, debug=False, threaded=True)


def _open_ui(url):
    import desktop
    if not desktop.show():
        webbrowser.open(url)


def _tray(url, detached=False):
    """A tray icon: open SkyBrief, or quit. Returns False if the tray isn't available.
    detached=True runs it alongside the desktop window (which needs the main thread)."""
    try:
        import pystray
        from PIL import Image, ImageDraw
    except ImportError:
        return False
    img = Image.new("RGBA", (64, 64), (11, 15, 20, 255))
    d = ImageDraw.Draw(img)
    d.rectangle([6, 14, 30, 50], fill=(62, 224, 127, 255))
    d.rectangle([34, 14, 58, 50], fill=(255, 92, 230, 255))
    icon = pystray.Icon("SkyBrief", img, "SkyBrief", menu=pystray.Menu(
        pystray.MenuItem("Open SkyBrief", lambda: _open_ui(url), default=True),
        pystray.MenuItem("Quit", lambda: (icon.stop(), __import__("desktop").quit_app()))))
    if detached:
        try:
            icon.run_detached()
            return True
        except Exception:
            logging.warning("Tray icon unavailable", exc_info=True)
            return False
    icon.run()
    return True


def main():
    ap = argparse.ArgumentParser(description="SkyBrief: flight companion for MSFS 2024")
    ap.add_argument("--demo", action="store_true", help="use a sample flight and sample VATSIM data")
    ap.add_argument("--lan", action="store_true", help="allow other devices on your network to open it")
    ap.add_argument("--port", type=int, default=5180)
    ap.add_argument("--no-browser", action="store_true", help="don't open any window (just run in the background)")
    ap.add_argument("--browser", action="store_true", help="use your web browser instead of SkyBrief's own window")
    ap.add_argument("--no-tray", action="store_true", help="don't show a tray icon")
    ap.add_argument("--msfs", nargs="+", metavar="CMD", help="install | autostart on|off | status (then exit)")
    a = ap.parse_args()

    if a.msfs:
        import msfs_setup
        msfs_setup.main(a.msfs)
        return
    url = f"http://127.0.0.1:{a.port}"
    if _already_running(a.port):
        if not a.no_browser:
            try:   # bring the running SkyBrief's window forward; otherwise open the browser
                shown = requests.post(url + "/api/window/show", headers={"X-SkyBrief": "1"}, timeout=3).json().get("ok")
            except Exception:
                shown = False
            if not shown:
                webbrowser.open(url)
        return

    _setup_log()
    account.load()
    account.cloud_url = (config.get("cloud_url") or account.DEFAULT_CLOUD).rstrip("/")
    if config.get("auto_update", True) and not a.demo:
        account.check_and_update()
    _apply_copilot()
    sim.listeners[:] = [_on_sim_sample, callouts.pilot.update, logbook.recorder.update]
    logbook.on_saved[:] = [lambda f: account.sync_logbook_async()]
    if not a.demo:
        threading.Thread(target=_account_loop, daemon=True).start()
    voice.on_warning[:] = [logbook.recorder.add_warning]
    voice.start()
    threading.Thread(target=_vatsim_logbook_loop, daemon=True).start()
    threading.Thread(target=_logbook_watchdog, daemon=True).start()
    ptt.on_text = _on_copilot_speech
    ptt.on_readback = atc_listener.on_your_transmission
    assistant.ctx_provider = _assistant_context
    if a.demo:
        import demo
        demo.install(state, vatsim, sim, hoppie)
    else:
        sim.start()
        hoppie.start_polling()
        ptt.start()
        atc_listener.start()
    _apply_hoppie()
    threading.Thread(target=vatspy.load, daemon=True).start()

    host = "0.0.0.0" if a.lan else "127.0.0.1"
    SERVE["lan"] = a.lan
    import desktop
    use_window = not a.no_browser and not a.browser and desktop.available()
    print(f"SkyBrief {account.VERSION} running at {url}" + ("" if paths.FROZEN else "  (Ctrl+C to quit)"))
    if use_window:
        # SkyBrief's own window: the server runs alongside; the window needs the main thread
        threading.Thread(target=_serve, args=(host, a.port), daemon=True).start()
        _wait_for_server(url)
        tray = False if a.no_tray else _tray(url, detached=True)
        try:
            desktop.run(url, tray_running=tray)
        except Exception:
            logging.exception("SkyBrief's window couldn't open; using the browser instead")
            webbrowser.open(url)
            if tray:
                threading.Event().wait()
        else:
            if tray and not desktop._win["quitting"]:
                threading.Event().wait()      # window loop ended but the tray is still up
        os._exit(0)
    if not a.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    if paths.FROZEN and not a.no_tray:
        threading.Thread(target=_serve, args=(host, a.port), daemon=True).start()
        if _tray(url):
            return
        threading.Event().wait()  # no tray available: keep serving
    _serve(host, a.port)


def _wait_for_server(url, seconds=10):
    import time as _t
    end = _t.time() + seconds
    while _t.time() < end:
        try:
            if requests.get(url + "/api/ping", timeout=1).ok:
                return
        except Exception:
            _t.sleep(0.2)


if __name__ == "__main__":
    main()
