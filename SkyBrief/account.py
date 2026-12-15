"""SkyBrief account (optional, free): sign-in for logbook sync, the leaderboard and the
checklist library, plus bug reports and automatic updates. SkyBrief works fully without signing in.
"""
import logging
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import uuid
import webbrowser
import zipfile

import requests

import paths

HERE = paths.APP_DIR
DATA = paths.DATA
STATE_PATH = paths.data("account.json")
VERSION = "0.6.1"

DEFAULT_CLOUD = "https://skybrief.bennyeheyman.workers.dev"   # your Cloudflare site (change if you get your own domain)

state = {"token": "", "email": ""}
cloud_url = DEFAULT_CLOUD
_lock = threading.Lock()
link = {"code": "", "url": ""}


# --- storage -------------------------------------------------------------------------------
def load():
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH, encoding="utf-8") as f:
                state.update(json.load(f))
        except Exception:
            pass


def save():
    os.makedirs(DATA, exist_ok=True)
    with _lock, open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f)


def device_id():
    """A stable ID for this PC: Windows' MachineGuid, hashed so it can't be traced back."""
    raw = None
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                           winreg.KEY_READ | winreg.KEY_WOW64_64KEY)
        raw = winreg.QueryValueEx(k, "MachineGuid")[0]
    except Exception:
        path = os.path.join(DATA, "device.txt")
        if os.path.exists(path):
            raw = open(path).read().strip()
        else:
            raw = str(uuid.uuid4())
            os.makedirs(DATA, exist_ok=True)
            open(path, "w").write(raw)
    return hashlib.sha256(("skybrief:" + raw).encode()).hexdigest()[:32]


# --- server calls --------------------------------------------------------------------------
def _headers():
    return {"authorization": "Bearer " + state["token"]} if state["token"] else {}


def call(method, path, **kw):
    r = requests.request(method, cloud_url + path, headers={**_headers(), **kw.pop("headers", {})}, timeout=kw.pop("timeout", 20), **kw)
    try:
        data = r.json()
    except ValueError:
        data = {}
    if not r.ok:
        raise RuntimeError(data.get("error") or f"Server error {r.status_code}")
    return data


def sign_in(email, password):
    d = call("POST", "/api/auth/login", json={"email": email, "password": password, "app": True})
    state.update(token=d["token"], email=email.strip().lower())
    save()
    sync_logbook_async()


def sign_in_browser():
    """Opens the website so you can sign in (Google works too); the app picks up the session."""
    d = call("POST", "/api/link/start")
    link.update(code=d["code"], url=d["url"])
    webbrowser.open(d["url"])

    def poll():
        for _ in range(180):
            time.sleep(3)
            try:
                r = requests.get(cloud_url + "/api/link/poll", params={"code": link["code"]}, timeout=10).json()
            except Exception:
                continue
            if r.get("token"):
                state["token"] = r["token"]
                try:
                    me = call("GET", "/api/me")
                    state["email"] = me.get("email", "")
                except Exception:
                    pass
                save()
                sync_logbook_async()
                return
            if r.get("error"):
                return
    threading.Thread(target=poll, daemon=True).start()
    return d["url"]


def sign_out():
    try:
        call("POST", "/api/auth/logout")
    except Exception:
        pass
    state.update(token="", email="")
    save()


def status():
    return {"signed_in": bool(state["token"]), "email": state["email"], "version": VERSION}


# --- logbook sync -----------------------------------------------------------------------------
def sync_logbook_async():
    threading.Thread(target=sync_logbook, daemon=True).start()


def sync_logbook():
    if not state["token"]:
        return 0
    import logbook
    done_path = os.path.join(DATA, "logbook_synced.json")
    done = set(json.load(open(done_path))) if os.path.exists(done_path) else set()
    sent = 0
    for f in logbook.list_flights():
        if f["id"] in done or f["id"].endswith("-demo"):
            continue
        try:
            call("POST", "/api/logbook", json=logbook.get_flight(f["id"]), timeout=30)
            done.add(f["id"])
            sent += 1
        except Exception:
            logging.warning("Logbook sync failed for one flight", exc_info=True)
            break
    os.makedirs(DATA, exist_ok=True)
    json.dump(sorted(done), open(done_path, "w"))
    return sent


# --- bug reports ------------------------------------------------------------------------------
def redact(text):
    """Strip anything that looks like a key, code, token or password before a log leaves the PC."""
    import re
    text = re.sub(r"sk-[A-Za-z0-9_\-]{8,}", "sk-[hidden]", text)
    text = re.sub(r"(?i)(logon|password|token|api[_-]?key|key|secret|authorization)([\"']?\s*[:=]\s*[\"']?)(?:Bearer\s+)?[^\s\"'&,}]+", r"\1\2[hidden]", text)
    text = re.sub(r"(?i)\b[0-9a-f]{32,}\b", "[hidden]", text)
    return text


def report_bug(text):
    log = ""
    path = os.path.join(DATA, "skybrief.log")
    if os.path.exists(path):
        with open(path, encoding="utf-8", errors="replace") as f:
            log = redact("".join(f.readlines()[-300:]))
    return call("POST", "/api/bugs", json={"text": text, "version": VERSION, "log": log})


# --- checklist library ------------------------------------------------------------------------
def checklist_download(code):
    return call("GET", f"/api/checklists/{code.strip()}")


def checklist_share(aircraft, match, lists):
    return call("POST", "/api/checklists", json={"aircraft": aircraft, "match": match, "lists": lists})


# --- updates -------------------------------------------------------------------------------------
def _newer(a, b):
    def parts(v):
        return [int(x) for x in str(v).split(".") if x.isdigit()]
    return parts(a) > parts(b)


def check_and_update():
    """On start: if the server has a newer version, download it, check its checksum, install it and restart.
    Never stops SkyBrief from starting: any problem is logged and the current version keeps running."""
    try:
        return _check_and_update()
    except Exception:
        logging.warning("Update failed; keeping the current version", exc_info=True)
        return False


def _check_and_update():
    try:
        u = requests.get(cloud_url + "/api/update", timeout=8).json()
    except Exception:
        logging.warning("Update check failed", exc_info=True)
        return False
    if not isinstance(u, dict) or not isinstance(u.get("version"), str):
        return False
    if not _newer(u.get("version", "0"), VERSION):
        return False
    if paths.FROZEN:
        url, sha = u.get("installer_url"), u.get("installer_sha256")
    else:
        url, sha = u.get("url"), u.get("sha256")
    if not url or not sha:
        return False
    print(f"Updating SkyBrief {VERSION} -> {u['version']}...")
    try:
        blob = requests.get(url, timeout=600).content
    except Exception as e:
        print("Update download failed:", e)
        return False
    if hashlib.sha256(blob).hexdigest().lower() != sha.lower():
        print("Update download didn't match its checksum; skipped.")
        return False
    if paths.FROZEN:
        import subprocess
        path = os.path.join(tempfile.gettempdir(), f"SkyBrief-Setup-{u['version']}.exe")
        with open(path, "wb") as f:
            f.write(blob)
        # The installer closes this copy, updates it, and starts the new version.
        subprocess.Popen([path, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"], close_fds=True)
        os._exit(0)
    keep = {"data", "config.json", ".venv"}
    with tempfile.TemporaryDirectory() as tmp:
        try:
            zipfile.ZipFile(io.BytesIO(blob)).extractall(tmp)
        except zipfile.BadZipFile:
            print("Update download wasn't a valid zip; skipped.")
            return False
        roots = [d for d in os.listdir(tmp) if os.path.isdir(os.path.join(tmp, d))]
        src = os.path.join(tmp, roots[0]) if len(roots) == 1 and not os.path.exists(os.path.join(tmp, "app.py")) else tmp
        if not os.path.isfile(os.path.join(src, "app.py")):
            print("Update download doesn't look like SkyBrief; skipped.")
            return False
        for name in os.listdir(src):
            if name in keep:
                continue
            dst = os.path.join(HERE, name)
            if os.path.isdir(dst):
                shutil.rmtree(dst)
            elif os.path.exists(dst):
                os.remove(dst)
            (shutil.copytree if os.path.isdir(os.path.join(src, name)) else shutil.copy2)(os.path.join(src, name), dst)
    print("Updated. Restarting...")
    os.execv(sys.executable, [sys.executable] + sys.argv)
