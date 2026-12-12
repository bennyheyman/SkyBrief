"""Cleaning up sim samples.

While MSFS loads, pauses or switches aircraft it can send a sample with some variables missing (None),
not-a-number, or wildly out of range. Everything that reads samples (copilot, callouts, logbook) runs them
through steady() first, which keeps the last good value for anything missing, the way a real instrument
holds its last reading during a glitch.
"""
import math

BOOLS = {"on_ground", "overspeed", "stall", "gear_down", "ap_appr", "has_loc", "parking_brake", "landing_lights",
         "taxi_lights", "strobes", "seatbelts", "ap_master", "at_arm"}
LIMITS = {"alt": (-2000, 100000), "alt_agl": (-500, 100000), "radio_alt": (-50, 100000), "ias": (0, 1000), "gs": (0, 2000),
          "vs": (-30000, 30000), "fuel_lbs": (0, 2_000_000), "lat": (-90, 90), "lon": (-180, 180), "hdg": (0, 360),
          "bank": (-180, 180)}


def _bad(k, v):
    if v is None or isinstance(v, (bytes, str)):
        return True
    if isinstance(v, bool):
        return False
    if isinstance(v, (int, float)):
        if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
            return True
        lo, hi = LIMITS.get(k, (-1e9, 1e9))
        return not lo <= v <= hi
    return False


def steady(d, prev=None):
    """A copy of sample d with missing/garbage values replaced by the previous sample's (or a safe default)."""
    if not d:
        return d
    prev = prev or {}
    out = {}
    for k, v in d.items():
        if _bad(k, v):
            pv = prev.get(k)
            if not _bad(k, pv):
                v = pv
            elif k in ("lat", "lon"):
                v = None          # no position: callers skip the sample
            else:
                v = False if k in BOOLS else 0
        out[k] = v
    return out
