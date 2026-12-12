"""Runway thresholds from the open OurAirports database, for touchdown-zone and centerline scoring.

Downloaded to the data folder on first use and refreshed monthly. If it can't be
downloaded, landings are still scored on rate and stability.
"""
import logging
import csv
import math
import os
import time

import requests

URL = "https://davidmegginson.github.io/ourairports-data/runways.csv"
import paths

PATH = paths.data("runways.csv")
_by_airport = {}


def _load():
    if _by_airport:
        return
    if not os.path.exists(PATH) or time.time() - os.path.getmtime(PATH) > 30 * 86400:
        try:
            r = requests.get(URL, timeout=60)
            r.raise_for_status()
            os.makedirs(os.path.dirname(PATH), exist_ok=True)
            with open(PATH, "wb") as f:
                f.write(r.content)
        except Exception:
            logging.warning("Runway data download failed", exc_info=True)
            if not os.path.exists(PATH):
                return
    with open(PATH, encoding="utf-8", errors="replace") as f:
        for row in csv.DictReader(f):
            try:
                ends = []
                for a, b in (("le", "he"), ("he", "le")):
                    ends.append({
                        "ident": row[f"{a}_ident"].upper(),
                        "lat": float(row[f"{a}_latitude_deg"]), "lon": float(row[f"{a}_longitude_deg"]),
                        "far_lat": float(row[f"{b}_latitude_deg"]), "far_lon": float(row[f"{b}_longitude_deg"]),
                        "displaced_ft": float(row.get(f"{a}_displaced_threshold_ft") or 0),
                        "length_ft": float(row.get("length_ft") or 0),
                    })
                _by_airport.setdefault(row["airport_ident"].upper(), []).extend(ends)
            except (ValueError, KeyError):
                continue


def _xy(lat0, lon0, lat, lon):
    """Local flat-earth feet east/north of lat0/lon0 (fine over a few miles)."""
    ft_per_deg = 364_000
    return ((lon - lon0) * ft_per_deg * math.cos(math.radians(lat0)), (lat - lat0) * ft_per_deg)


def find(icao, lat, lon, heading=None, ident=None):
    """The runway end you landed on: by ident if given, else the one whose centerline you're nearest."""
    _load()
    ends = _by_airport.get((icao or "").upper(), [])
    if ident:
        for e in ends:
            if e["ident"] == ident.upper():
                return e
    best, bd = None, 1e18
    for e in ends:
        along, cross = measure(e, lat, lon)
        if along is None:
            continue
        rwy_hdg = math.degrees(math.atan2(*_xy(e["lat"], e["lon"], e["far_lat"], e["far_lon"]))) % 360
        if heading is not None and abs((rwy_hdg - heading + 180) % 360 - 180) > 30:
            continue
        if -2000 < along < e["length_ft"] + 500 and abs(cross) < bd:
            best, bd = e, abs(cross)
    return best


def measure(end, lat, lon):
    """(feet past the threshold, feet left(-)/right(+) of centerline) for a point."""
    fx, fy = _xy(end["lat"], end["lon"], end["far_lat"], end["far_lon"])
    length = math.hypot(fx, fy)
    if length < 100:
        return None, None
    ux, uy = fx / length, fy / length
    px, py = _xy(end["lat"], end["lon"], lat, lon)
    along = px * ux + py * uy - end.get("displaced_ft", 0)
    cross = px * uy - py * ux
    return along, cross
