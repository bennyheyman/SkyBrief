"""Automatic logbook: records each flight from takeoff to landing, grades the landing, keeps a replay.

Flights are saved on this PC in data/logbook/ (one JSON file per flight). Cloud sync to your
SkyBrief account comes with accounts (phase 6).
"""
import logging
import json
import math
import os
import time
import uuid
from collections import deque

import runways
import vatspy

import paths
from samples import steady

DIR = paths.data("logbook")
TRACK_EVERY = 10  # seconds between replay points
on_saved = []     # functions called after a flight is saved (cloud sync)


def _nm(a, b, c, d):
    p1, p2 = math.radians(a), math.radians(c)
    x = math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(math.radians(d - b))
    return 3440.065 * math.acos(max(-1.0, min(1.0, x)))


def nearest_airport(lat, lon, max_nm=8):
    """Nearest airport within max_nm, or None (also None when airport data can't be downloaded)."""
    if lat is None or lon is None or not vatspy.available():
        return None
    best, bd = None, max_nm
    for icao, a in vatspy.airports.items():
        if abs(a["lat"] - lat) > 0.3 or abs(a["lon"] - lon) > 0.4:
            continue
        dist = _nm(lat, lon, a["lat"], a["lon"])
        if dist < bd:
            best, bd = icao, dist
    return best


# --- grading ---------------------------------------------------------------------------
def _rate_score(fpm):
    a = abs(fpm)
    for lim, sc in ((100, 100), (180, 95), (250, 88), (350, 78), (500, 65), (700, 45)):
        if a <= lim:
            return sc
    return 20


def _tdz_score(ft):
    if ft < 0:
        return 20
    if 800 <= ft <= 2500:
        return 100
    if 500 <= ft <= 3000:
        return 85
    if ft <= 4000:
        return 65
    return 40


def _cl_score(ft):
    a = abs(ft)
    return 100 if a <= 10 else 85 if a <= 25 else 65 if a <= 50 else 40


def grade(landing):
    parts = [(_rate_score(landing["rate_fpm"]), 0.40)]
    if landing.get("tdz_ft") is not None:
        parts.append((_tdz_score(landing["tdz_ft"]), 0.25))
    if landing.get("centerline_ft") is not None:
        parts.append((_cl_score(landing["centerline_ft"]), 0.20))
    if landing.get("stable") is not None:
        parts.append((100 if landing["stable"] else 50, 0.15))
    score = sum(s * w for s, w in parts) / sum(w for _, w in parts)
    for cut, letter in ((97, "A+"), (92, "A"), (88, "A-"), (84, "B+"), (80, "B"), (75, "B-"),
                        (70, "C+"), (65, "C"), (60, "C-"), (50, "D")):
        if score >= cut:
            return letter, round(score)
    return "F", round(score)


# --- recorder ---------------------------------------------------------------------------
class Recorder:
    def __init__(self):
        self.flight = None
        self.prev = None
        self.recent = deque(maxlen=12)       # last ~3 s of samples, for the touchdown rate
        self.ctx = {"ofp": None, "callsign": "", "aircraft": "", "stable": None, "warnings": []}
        self.last_track = 0
        self.landed_at = None
        self.vatsim_seen = False
        self.atc = []

    def _event(self, kind, d, note=""):
        self.flight["events"].append({"t": round(time.time() - self.flight["t0"]), "kind": kind, "note": note,
                                      "lat": d.get("lat"), "lon": d.get("lon"), "alt": round(d.get("alt") or 0)})

    def update(self, d):
        d = steady(d, self.prev)
        if not d or d.get("lat") is None:
            return
        p = self.prev or d
        self.prev = d
        self.recent.append(d)
        now = time.time()

        if self.flight is None:
            if p.get("on_ground") and not d.get("on_ground") and (d.get("ias") or 0) > 60:
                self._start(d)
            return

        f = self.flight
        if now - self.last_track >= TRACK_EVERY:
            self.last_track = now
            f["track"].append([round(now - f["t0"]), round(d["lat"], 5), round(d["lon"], 5), round(d.get("alt") or 0),
                               round(d.get("ias") or 0), round(d.get("gs") or 0), round(d.get("vs") or 0)])
        vs = d.get("vs") or 0
        if "toc" not in f["_flags"] and f["_flags"].get("climbed") and abs(vs) < 300 and (d.get("alt") or 0) > 10000:
            f["_flags"]["toc"] = True
            self._event("Top of climb", d)
        if vs > 1000:
            f["_flags"]["climbed"] = True
        if "toc" in f["_flags"] and "tod" not in f["_flags"] and vs < -1000:
            f["_flags"]["tod"] = True
            self._event("Top of descent", d)
        f["max_alt"] = max(f["max_alt"], round(d.get("alt") or 0))

        if not p.get("on_ground") and d.get("on_ground") and self.landed_at is None:
            self._touchdown(d)
        if self.landed_at and (d.get("gs") or 0) < 40:
            self._finish(d)
        elif self.landed_at and not d.get("on_ground") and now - self.landed_at > 5:
            self.landed_at = None                 # touch-and-go / bounce: keep recording
            self._event("Airborne again", d)

    def add_warning(self, text):
        if self.flight:
            self._event("Warning", self.prev or {}, text)

    def _start(self, d):
        ofp = self.ctx.get("ofp") or {}
        dep = nearest_airport(d["lat"], d["lon"]) or (ofp.get("origin") or {}).get("icao", "")
        now = time.time()
        self.flight = {"id": time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4], "t0": now,
                       "takeoff_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
                       "dep": dep, "arr": "", "planned_arr": (ofp.get("destination") or {}).get("icao", ""),
                       "callsign": self.ctx.get("callsign", ""), "aircraft": self.ctx.get("aircraft", ""),
                       "route": ofp.get("route", ""), "fuel_start_lbs": d.get("fuel_lbs"),
                       "track": [], "events": [], "max_alt": 0, "_flags": {}}
        self.last_track = 0
        self.landed_at = None
        self.vatsim_seen = False
        self.atc = []
        self.ctx["stable"] = None
        self._event("Takeoff", d, dep)

    def _touchdown(self, d):
        f = self.flight
        self.landed_at = time.time()
        airborne = [s for s in self.recent if not s.get("on_ground")]
        rate = (airborne[-1].get("vs") if airborne else d.get("vs")) or 0  # vertical speed just before touchdown
        arr = nearest_airport(d["lat"], d["lon"]) or f["planned_arr"]
        landing = {"rate_fpm": round(rate), "ias": round(d.get("ias") or 0), "tdz_ft": None, "centerline_ft": None,
                   "runway": "", "stable": self.ctx.get("stable")}
        try:
            ofp = self.ctx.get("ofp") or {}
            ident = (ofp.get("destination") or {}).get("runway") if arr == ofp.get("destination", {}).get("icao") else None
            rwy = runways.find(arr, d["lat"], d["lon"], d.get("hdg"), ident)
            if rwy:
                along, cross = runways.measure(rwy, d["lat"], d["lon"])
                if along is not None and -3000 < along < rwy["length_ft"] + 1000 and abs(cross) < 400:
                    landing.update(tdz_ft=round(along), centerline_ft=round(cross, 1), runway=rwy["ident"])
        except Exception:
            logging.warning("Couldn't measure the landing on the runway", exc_info=True)
            pass
        landing["grade"], landing["score"] = grade(landing)
        f["arr"] = arr
        f["landing"] = landing
        f["landing_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.landed_at))
        self._event("Touchdown", d, f"{landing['rate_fpm']} fpm, {landing['grade']}")

    def _finish(self, d):
        f = self.flight
        f["minutes"] = round((self.landed_at - f["t0"]) / 60)
        if f.get("fuel_start_lbs") is not None and d.get("fuel_lbs") is not None:
            f["fuel_used_lbs"] = round(f["fuel_start_lbs"] - d["fuel_lbs"])
        f["vatsim"] = self.vatsim_seen
        f["atc"] = self.atc
        f.pop("_flags", None)
        if not f.get("status"):
            f["status"] = "diverted" if f.get("planned_arr") and f.get("arr") and f["arr"] != f["planned_arr"] else "complete"
        save(f)
        for fn in on_saved:
            try:
                fn(f)
            except Exception:
                logging.warning("After-save step failed", exc_info=True)
                pass
        self.flight = None
        self.landed_at = None

    def abort(self, reason):
        """The flight ended without a landing (the sim closed, or you quit to the menu mid-air).
        Save what we have as Incomplete instead of losing it."""
        f = self.flight
        if not f:
            return None
        now = time.time()
        f["minutes"] = round((now - f["t0"]) / 60)
        last = self.prev or {}
        if f.get("fuel_start_lbs") is not None and last.get("fuel_lbs") is not None:
            f["fuel_used_lbs"] = round(f["fuel_start_lbs"] - last["fuel_lbs"])
        f["vatsim"] = self.vatsim_seen
        f["atc"] = self.atc
        f["status"] = "incomplete"
        f["remarks"] = (f.get("remarks") or reason)
        if last:
            self._event("Flight ended", last, reason)
        f.pop("_flags", None)
        save(f)
        self.flight = None
        self.landed_at = None
        return f

    # called about once a minute by the app with VATSIM data
    def vatsim_tick(self, own, controllers, com_freqs):
        if not self.flight:
            return
        if own and own.get("status") == "connected":
            self.vatsim_seen = True
        for c in controllers:
            try:
                f = float(c.get("frequency") or 0)
            except (TypeError, ValueError):
                continue
            tuned = []
            for x in com_freqs or []:
                try:
                    tuned.append(float(x))
                except (TypeError, ValueError):
                    pass
            if f and any(abs(f - x) < 0.004 for x in tuned) and c.get("callsign") and c["callsign"] not in self.atc:
                self.atc.append(c["callsign"])


# --- storage -----------------------------------------------------------------------------
def save(f):
    os.makedirs(DIR, exist_ok=True)
    with open(os.path.join(DIR, f["id"] + ".json"), "w", encoding="utf-8") as fh:
        json.dump(f, fh)


def list_flights():
    if not os.path.isdir(DIR):
        return []
    out = []
    for name in sorted(os.listdir(DIR), reverse=True):
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(DIR, name), encoding="utf-8") as fh:
                f = json.load(fh)
            out.append({k: f.get(k) for k in ("id", "takeoff_utc", "dep", "arr", "callsign", "aircraft", "minutes",
                                               "landing", "vatsim", "atc", "fuel_used_lbs", "max_alt", "status",
                                               "remarks", "planned_arr")})
        except Exception:
            continue
    return out


def get_flight(fid):
    path = os.path.join(DIR, os.path.basename(fid) + ".json")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


STATUSES = ("complete", "diverted", "incomplete")


def update_flight(fid, status=None, remarks=None):
    """Change a flight's status (complete / diverted / incomplete) or your remarks about it."""
    f = get_flight(fid)
    if status is not None:
        if status not in STATUSES:
            raise ValueError("Status must be complete, diverted or incomplete.")
        f["status"] = status
    if remarks is not None:
        f["remarks"] = str(remarks)[:2000]
    save(f)
    return f


def delete_flight(fid):
    path = os.path.join(DIR, os.path.basename(fid) + ".json")
    if os.path.exists(path):
        os.remove(path)


recorder = Recorder()
