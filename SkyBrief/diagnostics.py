"""Check my setup: one button in Settings that looks at everything SkyBrief needs and says how to fix what's wrong.

Each check returns {"id", "name", "status", "detail", "fix"} where status is
  ok    - working
  warn  - works, but something is worth a look
  fail  - won't work until fixed
  off   - optional and not set up (that's fine)
Network checks run side by side so the whole thing takes a few seconds at most.
"""
import importlib.util
import os
import time
from concurrent.futures import ThreadPoolExecutor

import requests

import account
import ai
import hoppie
import msfs_setup
import paths
import ptt
import sim
import simbrief
import vatsim
import voice


def _r(id_, name, status, detail, fix=""):
    return {"id": id_, "name": name, "status": status, "detail": detail, "fix": fix}


def _has(mod):
    try:
        return importlib.util.find_spec(mod) is not None
    except Exception:
        return False


def check_simbrief(cfg):
    user, uid = (cfg.get("simbrief_user") or "").strip(), (cfg.get("simbrief_id") or "").strip()
    if not user and not uid:
        return _r("simbrief", "SimBrief", "fail", "No SimBrief username or Pilot ID yet.",
                  "Add it under Settings → SimBrief and Hoppie.")
    try:
        d = simbrief.fetch_raw(user, uid)
        o = d.get("origin", {}).get("icao_code", "?"), d.get("destination", {}).get("icao_code", "?")
        return _r("simbrief", "SimBrief", "ok", f"Found your latest plan: {o[0]} → {o[1]}.")
    except Exception as e:
        msg = str(e)
        if "ConnectionError" in type(e).__name__ or "Timeout" in type(e).__name__:
            return _r("simbrief", "SimBrief", "fail", "Couldn't reach SimBrief.", "Check your internet connection, then try again.")
        return _r("simbrief", "SimBrief", "fail", msg[:200], "Check the username or Pilot ID, and that you've made at least one plan.")


def check_sim():
    if sim.state.get("connected"):
        a = sim.state.get("aircraft") or "an aircraft"
        return _r("sim", "MSFS connection", "ok", f"Connected. Flying {a}.")
    if not _has("SimConnect"):
        return _r("sim", "MSFS connection", "fail", "The SimConnect package is missing.", "Reinstall SkyBrief (or run start.bat again).")
    err = sim.state.get("error") or ""
    return _r("sim", "MSFS connection", "warn", "Not connected to MSFS right now." + (f" ({err})" if err else ""),
              "Start MSFS 2024 and load into a flight. SkyBrief connects by itself.")


def check_msfs_package():
    try:
        s = msfs_setup.status()
    except Exception as e:
        return _r("msfs", "Inside MSFS", "warn", f"Couldn't check: {e}")
    if not s.get("msfs_found"):
        return _r("msfs", "Inside MSFS", "off", "MSFS 2024 isn't installed on this PC (or SkyBrief can't find it).",
                  "Fine if you run MSFS elsewhere. Otherwise see Settings → Inside MSFS.")
    if not s.get("efb_installed"):
        return _r("msfs", "Inside MSFS", "warn", "The SkyBrief EFB app isn't in your Community folder.",
                  "Settings → Inside MSFS → Install.")
    bits = ["EFB app installed"]
    bits.append("toolbar button installed" if s.get("panel_installed") else "no toolbar button")
    bits.append("starts with MSFS" if s.get("autostart") else "doesn't start with MSFS")
    return _r("msfs", "Inside MSFS", "ok", ", ".join(bits).capitalize() + ".")


def check_vatsim(callsign):
    try:
        data = vatsim.get_data(max_age=60)
    except Exception:
        return _r("vatsim", "VATSIM", "fail", "Couldn't reach the VATSIM data feed.", "Check your internet connection. VATSIM may also be down briefly.")
    n_atc = sum(1 for c in data.get("controllers", []) if c.get("facility", 0) > 0)
    me = vatsim.own_flight(callsign, data) if callsign else None
    if me:
        return _r("vatsim", "VATSIM", "ok", f"You're connected as {callsign}. {n_atc} controllers online.")
    return _r("vatsim", "VATSIM", "ok", f"VATSIM data is coming in ({n_atc} controllers online). You're not connected right now, which is fine.")


def check_hoppie(cfg, callsign):
    code = (cfg.get("hoppie_logon") or "").strip()
    if not code:
        return _r("hoppie", "Text clearances (Hoppie)", "off", "No Hoppie logon code.",
                  "Optional. Get one free at hoppie.nl/acars and add it in Settings to request clearances by text.")
    try:
        r = requests.post(hoppie.URL, data={"logon": code, "from": callsign or "SKYBRF", "to": "SERVER", "type": "ping", "packet": ""}, timeout=12)
        t = r.text.strip()
    except Exception:
        return _r("hoppie", "Text clearances (Hoppie)", "fail", "Couldn't reach Hoppie.", "Check your internet connection.")
    if t.startswith("ok"):
        return _r("hoppie", "Text clearances (Hoppie)", "ok", "Your logon code works.")
    if "logon" in t.lower() or "illegal" in t.lower():
        return _r("hoppie", "Text clearances (Hoppie)", "fail", "Hoppie didn't accept your logon code.", "Copy it again from hoppie.nl/acars (no spaces).")
    return _r("hoppie", "Text clearances (Hoppie)", "warn", f"Hoppie replied: {t[:120]}")


def check_cloud():
    try:
        u = requests.get(account.cloud_url + "/api/update", timeout=8).json()
    except Exception:
        return _r("updates", "Updates", "warn", "Couldn't reach the SkyBrief website to check for updates.",
                  "Everything else still works. Check your internet connection.")
    latest = u.get("version") or account.VERSION
    if account._newer(latest, account.VERSION):
        return _r("updates", "Updates", "warn", f"Version {latest} is out (you have {account.VERSION}).", "Restart SkyBrief to update.")
    return _r("updates", "Updates", "ok", f"Up to date (version {account.VERSION}).")


def check_voice(cfg):
    if not cfg.get("voice_on", True):
        return _r("voice", "Copilot voice", "off", "The copilot voice is turned off.", "Turn it on under Settings → Copilot voice.")
    if ai.ready()["voice"] and cfg.get("natural_voice", True):
        return _r("voice", "Copilot voice", "ok", "Using the natural voice (OpenAI).")
    if not _has("pyttsx3"):
        return _r("voice", "Copilot voice", "fail", "The Windows voice package is missing, so callouts are on screen only.",
                  "Reinstall SkyBrief (or run start.bat again).")
    st = voice.status()
    if not st.get("ok", True):
        return _r("voice", "Copilot voice", "fail", f"Windows voice didn't start: {st.get('error') or 'unknown error'}.",
                  "Check Windows Settings → Time & language → Speech has a voice installed.")
    return _r("voice", "Copilot voice", "ok", "Using the Windows voice.")


def check_ptt(cfg):
    out = []
    if not isinstance(cfg.get("ptt_button"), int) or isinstance(cfg.get("ptt_button"), bool):
        out.append(_r("ptt", "Push-to-talk button", "warn", "No push-to-talk button set, so voice commands are off.",
                      "Settings or Copilot → Push-to-talk → Set button, then press a joystick button."))
    else:
        dev = cfg.get("ptt_device") if isinstance(cfg.get("ptt_device"), str) and cfg.get("ptt_device") else "Joystick"
        devices = ptt.list_devices()
        if devices and dev not in devices:
            out.append(_r("ptt", "Push-to-talk button", "warn", f"Button set on \"{dev}\", which isn't plugged in right now.",
                          "Plug it in, or set the button again."))
        else:
            out.append(_r("ptt", "Push-to-talk button", "ok", f"{dev}, button {int(cfg['ptt_button']) + 1}."))
    mics = ptt.list_mics()
    if not _has("sounddevice"):
        out.append(_r("mic", "Microphone", "fail", "The audio package is missing.", "Reinstall SkyBrief (or run start.bat again)."))
    elif not mics:
        out.append(_r("mic", "Microphone", "fail", "No microphone found.", "Plug in a headset or mic, and allow microphone access in Windows privacy settings."))
    else:
        out.append(_r("mic", "Microphone", "ok", f"{len(mics)} found. Using {'your Windows default' if cfg.get('ptt_mic') is None else 'the one you picked'}."))
    if cfg.get("ptt_button") is not None and not os.path.isdir(ptt.MODEL_DIR) and not ai.ready()["speech"]:
        out.append(_r("speech", "Speech recognition", "warn", "The offline speech model downloads the first time you use push-to-talk (about 40 MB).",
                      "Nothing to do. It's a one-time download."))
    return out


def check_ai():
    import local_stt
    r = ai.ready()
    if not ai.keys.get("anthropic"):
        return _r("ai", "AI features", "off", "No Anthropic key entered.",
                  "Optional. Add your Anthropic key in Settings → AI features for the ATC listener and assistant.")
    st = local_stt.status()
    if st == "ready":
        return _r("ai", "AI features", "ok", "Anthropic key entered, and free speech recognition is running on this PC.")
    if st == "downloading":
        return _r("ai", "AI features", "ok", "Anthropic key entered. The free speech model is downloading (one time, about 140 MB).")
    if st == "error":
        return _r("ai", "AI features", "warn", "The free speech model couldn't download.",
                  "Check your internet connection, then restart SkyBrief. It downloads once (about 140 MB).")
    if r["listener"]:
        return _r("ai", "AI features", "ok", "Anthropic key entered. Speech recognition uses your OpenAI key.")
    return _r("ai", "AI features", "warn", "The ATC listener needs speech recognition, which isn't installed.",
              "Close SkyBrief and run start.bat again to install the free speech recognition. No OpenAI key needed.")


def check_disk():
    try:
        p = paths.data(".write-test")
        with open(p, "w") as f:
            f.write("ok")
        os.remove(p)
        return _r("files", "Saving files", "ok", f"Settings and logbook saved in {paths.USER_DIR}.")
    except Exception as e:
        return _r("files", "Saving files", "fail", f"SkyBrief can't save files: {e}", "Check the folder isn't read-only or full.")


def run(cfg, callsign="", demo=False):
    t = time.time()
    with ThreadPoolExecutor(max_workers=5) as ex:
        net = {"simbrief": ex.submit(check_simbrief, cfg) if not demo else None,
               "vatsim": ex.submit(check_vatsim, callsign),
               "hoppie": ex.submit(check_hoppie, cfg, callsign),
               "updates": ex.submit(check_cloud)}

        def get(k, name):
            f = net[k]
            if f is None:
                return _r(k, name, "ok", "Demo mode uses a sample plan.")
            try:
                return f.result(timeout=25)
            except Exception as e:
                return _r(k, name, "warn", f"Check didn't finish: {e}")
        results = [get("simbrief", "SimBrief"), check_sim(), check_msfs_package(), get("vatsim", "VATSIM"),
                   get("hoppie", "Text clearances (Hoppie)"), check_voice(cfg), *check_ptt(cfg), check_ai(),
                   check_disk(), get("updates", "Updates")]
    worst = "fail" if any(r["status"] == "fail" for r in results) else "warn" if any(r["status"] == "warn" for r in results) else "ok"
    return {"results": results, "overall": worst, "seconds": round(time.time() - t, 1)}
