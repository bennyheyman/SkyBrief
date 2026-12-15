"""Airport positions and center (FIR) boundaries from the open VATSpy data project.

Downloaded once and cached for a week in the app's data folder.
"""
import logging
import json
import os
import time
import requests

BASE = "https://raw.githubusercontent.com/vatsimnetwork/vatspy-data-project/master/"
import paths

DATA_DIR = paths.DATA
MAX_AGE = 7 * 86400

airports = {}        # ICAO -> {name, lat, lon, iata, fir}
_fir_by_prefix = {}  # callsign prefix or ICAO -> [boundary ids]
_fir_names = {}      # boundary id -> name
_uirs = {}           # UIR id -> [FIR ICAOs]
boundaries = {}      # boundary id -> GeoJSON feature
_bbox = {}           # boundary id -> (min lon, min lat, max lon, max lat)
_loaded = False


def _download(name):
    os.makedirs(DATA_DIR, exist_ok=True)
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path) or time.time() - os.path.getmtime(path) > MAX_AGE:
        try:
            r = requests.get(BASE + name, timeout=60)
            r.raise_for_status()
            with open(path, "wb") as f:
                f.write(r.content)
        except Exception:
            logging.warning("VATSpy data download failed", exc_info=True)
            if not os.path.exists(path):
                raise
    return path


_failed_at = [0.0]


def load():
    """Load VATSpy data (downloads it the first time). Raises if it isn't available yet; after a failed
    download it doesn't try again for 5 minutes, so being offline never stalls the sim connection."""
    if _loaded:
        return
    if time.time() - _failed_at[0] < 300:
        raise ConnectionError("VATSpy data isn't downloaded yet (no internet?)")
    try:
        _load()
    except Exception:
        _failed_at[0] = time.time()
        raise


def available():
    try:
        load()
        return True
    except Exception:
        return False


def _load():
    global _loaded
    section = None
    with open(_download("VATSpy.dat"), encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith(";"):
                continue
            if line.startswith("["):
                section = line.strip("[]")
                continue
            p = line.split("|")
            if section == "Airports" and len(p) >= 6:
                try:
                    icao = p[0].upper()
                    entry = {"name": p[1], "lat": float(p[2]), "lon": float(p[3]), "iata": p[4], "fir": p[5]}
                except ValueError:
                    continue
                # Big airports appear more than once (KLAX: "Los Angeles Intl" / LAX, then "SOCAL Combined" / SCT).
                # Keep the first, real airport, and remember every code so LAX_DEP and SCT_APP both map to KLAX.
                if icao in airports:
                    if entry["iata"]:
                        airports[icao].setdefault("aliases", []).append(entry["iata"].upper())
                else:
                    airports[icao] = entry
            elif section == "FIRs" and len(p) >= 4:
                icao, name, prefix, bid = p[0].upper(), p[1], p[2].upper(), p[3]
                _fir_names.setdefault(bid, name)
                for key in {icao, prefix} - {""}:
                    lst = _fir_by_prefix.setdefault(key, [])
                    if bid not in lst:
                        lst.append(bid)
            elif section == "UIRs" and len(p) >= 3:
                _uirs[p[0].upper()] = [x.strip().upper() for x in p[-1].split(",") if x.strip()]

    with open(_download("Boundaries.geojson"), encoding="utf-8") as f:
        for feat in json.load(f).get("features", []):
            boundaries[feat["properties"]["id"]] = feat
            xs, ys = [], []
            for poly in _polys(feat):
                for x, y in ((c[0], c[1]) for c in poly[0]):
                    xs.append(x)
                    ys.append(y)
            _bbox[feat["properties"]["id"]] = (min(xs), min(ys), max(xs), max(ys)) if xs else (0, 0, 0, 0)
    _loaded = True


def center_boundaries(callsign):
    """Boundary ids for a CTR/FSS callsign such as LAX_CTR, LON_C_CTR or EGTT_N_CTR."""
    if not available():
        return []
    parts = callsign.upper().split("_")[:-1]  # drop _CTR / _FSS
    while parts:
        key = "_".join(parts)
        if key in _fir_by_prefix:
            return list(_fir_by_prefix[key])
        if key in _uirs:
            ids = []
            for fir in _uirs[key]:
                ids += _fir_by_prefix.get(fir, [])
            return ids
        parts.pop()
    return []


def fir_name(bid):
    return _fir_names.get(bid, bid)


# --- geometry -------------------------------------------------------------
def _in_ring(lon, lat, ring):
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def _polys(feat):
    geom = feat.get("geometry") or {}
    polys = geom.get("coordinates", [])
    return [polys] if geom.get("type") == "Polygon" else polys


def point_in_feature(lat, lon, feat):
    bx = _bbox.get(feat["properties"]["id"])
    if bx and not (bx[0] <= lon <= bx[2] and bx[1] <= lat <= bx[3]):
        return False
    for poly in _polys(feat):
        if poly and _in_ring(lon, lat, poly[0]) and not any(_in_ring(lon, lat, h) for h in poly[1:]):
            return True
    return False


def firs_along(points):
    """Ordered list of boundary ids that a route passes through (non-oceanic and oceanic)."""
    if not available():
        return []
    found = []
    for p in points:
        for bid, feat in boundaries.items():
            if bid not in found and point_in_feature(p["lat"], p["lon"], feat):
                found.append(bid)
    return found
