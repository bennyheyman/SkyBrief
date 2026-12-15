"""VATSIM live data: ATC along your route, your own flight, and the live map layers."""
import math
import re
import time
import requests

import vatspy

DATA_URL = "https://data.vatsim.net/v3/vatsim-data.json"
FACILITY = {0: "OBS", 1: "FSS", 2: "DEL", 3: "GND", 4: "TWR", 5: "APP", 6: "CTR"}
ORDER = ["DEL", "GND", "TWR", "APP", "CTR", "FSS"]

_cache = {"t": 0, "data": None}
_iata = {}


def get_data(max_age=15):
    if _cache["data"] is None or time.time() - _cache["t"] > max_age:
        r = requests.get(DATA_URL, timeout=20)
        r.raise_for_status()
        _cache.update(t=time.time(), data=r.json())
    return _cache["data"]


def _airport_for(callsign):
    """KLAX_TWR / LAX_TWR / LAX_N_APP -> (ICAO, airport dict) or (None, None)."""
    if not vatspy.available():
        return (None, None)
    if not _iata:
        for icao, a in vatspy.airports.items():
            for code in [a["iata"]] + a.get("aliases", []):
                if code:
                    _iata.setdefault(code.upper(), icao)
    first = callsign.upper().split("_")[0]
    icao = first if first in vatspy.airports else _iata.get(first)
    return (icao, vatspy.airports[icao]) if icao else (None, None)


_HOPPIE = [r"HOPPIE\W{0,3}(?:LOGON|CODE|STATION|ID)?\W{0,3}([A-Z][A-Z0-9]{2,4})\b",
           r"(?:PDC|DCL|CPDLC|DATALINK)\W{1,3}(?:VIA|ON|AT|LOGON|TO)?\W{0,3}(?:HOPPIE\W{0,3})?(?:LOGON|CODE|STATION)?\W{0,3}([A-Z][A-Z0-9]{2,4})\b",
           r"LOGON\W{0,3}(?:CODE|TO)?\W{0,3}([A-Z][A-Z0-9]{2,4})\b"]
_NOT_STATION = {"VIA", "CODE", "WITH", "HERE", "LOGON", "STATION", "AVAIL", "AVAILABLE", "ONLY", "FROM", "THE", "AND", "FOR",
                "PDC", "DCL", "CPDLC", "HOPPIE", "ACARS", "USE", "USING", "IS", "ON", "OPEN", "ACTIVE", "TEXT", "VOICE", "NOT",
                "WWW", "HTTP", "HTTPS", "PLEASE", "SEND", "REQUEST", "REQ"}


def hoppie_station(info):
    """The Hoppie logon a controller tells pilots to use in their info, e.g. 'PDC via Hoppie: KLAX' -> 'KLAX'."""
    up = (info or "").upper()
    for pat in _HOPPIE:
        for m in re.finditer(pat, up):
            code = m.group(1)
            if code not in _NOT_STATION:
                return code
    m = re.search(r"\b(?:PDC|DCL|CPDLC|DATALINK|HOPPIE)\b(.{0,60})", up)
    if m:
        for code in re.findall(r"\b([A-Z]{4})\b", m.group(1)):
            if code not in _NOT_STATION and code not in {"AVAI", "USES", "CODE", "THIS", "THAT", "WILL", "SEND", "WHEN"}:
                return code
    return ""


def _controller(c):
    info = " ".join(c.get("text_atis") or []) if isinstance(c.get("text_atis"), list) else ""
    return {
        "callsign": c.get("callsign", ""),
        "name": c.get("name", ""),
        "frequency": c.get("frequency", ""),
        "facility": FACILITY.get(c.get("facility"), "?"),
        "info": info,
        "hoppie": hoppie_station(info),
        "logon_time": c.get("logon_time", ""),
    }


def _is_atc(c):
    fac = c.get("facility")
    return isinstance(fac, int) and fac > 0 and not (c.get("callsign") or "").upper().endswith("_OBS")


def airport_atc(icao, data):
    icao = (icao or "").upper()
    ctl = []
    for c in data.get("controllers", []):
        f = FACILITY.get(c.get("facility"))
        if _is_atc(c) and f in ("DEL", "GND", "TWR", "APP") and _airport_for(c["callsign"])[0] == icao:
            ctl.append(_controller(c))
    ctl.sort(key=lambda c: ORDER.index(c["facility"]))
    atis = [{
        "callsign": a.get("callsign", ""),
        "frequency": a.get("frequency", ""),
        "code": a.get("atis_code") or "",
        "text": " ".join(a.get("text_atis") or []),
    } for a in data.get("atis", []) if _airport_for(a.get("callsign", ""))[0] == icao]
    return {"icao": icao, "controllers": ctl, "atis": atis}


_SHORT = re.compile(r"\b(international|intl|airport|regional|rgnl|municipal|muni|county|field|executive|exec|metropolitan|metro|airpark)\b\.?", re.I)
WORD = {"DEL": "Clearance", "GND": "Ground", "TWR": "Tower", "APP": "Approach"}


def _place(name):
    n = _SHORT.sub("", name or "").replace("/", " ")
    return re.sub(r"\s+", " ", n).strip(" -,") or name


def radio_name(c):
    """What you call the controller on frequency: 'Van Nuys Ground', 'Los Angeles Approach', 'Los Angeles Center'."""
    fac, cs = c.get("facility"), (c.get("callsign") or "").upper()
    if fac in WORD:
        icao, apt = _airport_for(cs)
        place = _place(apt["name"]) if apt else cs.split("_")[0]
        word = "Departure" if fac == "APP" and cs.endswith("_DEP") else WORD[fac]
        return f"{place} {word}"
    ids = vatspy.center_boundaries(cs)
    place = vatspy.fir_name(ids[0]) if ids else cs.split("_")[0]
    if fac == "FSS":
        return place if re.search(r"radio|control|center|centre", place, re.I) else f"{place} Radio"
    return place if re.search(r"center|centre|control|radar", place, re.I) else f"{place} Center"


def clearance_from(icao, data, max_app_nm=40):
    """Who to ask for clearance at an airport, top down: Delivery, Ground, Tower, Approach/Departure
    (within max_app_nm), then the Center (or FSS) whose airspace the airport is in. None if nobody covers it."""
    icao = (icao or "").upper()
    local = airport_atc(icao, data)["controllers"]
    pick, why = (local[0], "at the airport") if local else (None, "")
    apt = vatspy.airports.get(icao) if vatspy.available() else None
    if not pick and apt:
        apps = []
        for c in data.get("controllers", []):
            if _is_atc(c) and FACILITY.get(c.get("facility")) == "APP":
                _, a = _airport_for(c["callsign"])
                if a:
                    d = _nm(apt["lat"], apt["lon"], a["lat"], a["lon"])
                    if d <= max_app_nm:
                        apps.append((d, c))
        if apps:
            apps.sort(key=lambda x: x[0])
            pick, why = _controller(apps[0][1]), "approach covering the airport (top-down)"
    if not pick and apt:
        for want in ("CTR", "FSS"):
            for c in data.get("controllers", []):
                if _is_atc(c) and FACILITY.get(c.get("facility")) == want:
                    for bid in vatspy.center_boundaries(c["callsign"]):
                        feat = vatspy.boundaries.get(bid)
                        if feat and vatspy.point_in_feature(apt["lat"], apt["lon"], feat):
                            pick, why = _controller(c), ("center covering the airport (top-down)" if want == "CTR" else "flight service covering the airport")
                            break
                    if pick:
                        break
            if pick:
                break
    if not pick:
        return None
    pick["radio_name"] = radio_name(pick)
    pick["why"] = why
    return pick


def route_centers(route_points, data):
    """Center/FSS controllers online whose airspace your route passes through, in route order."""
    along = vatspy.firs_along(route_points)
    out = []
    for c in data.get("controllers", []):
        if not _is_atc(c) or FACILITY.get(c.get("facility")) not in ("CTR", "FSS"):
            continue
        ids = vatspy.center_boundaries(c["callsign"])
        hits = [b for b in ids if b in along]
        if hits:
            item = _controller(c)
            item["sector"] = vatspy.fir_name(hits[0])
            item["order"] = along.index(hits[0])
            out.append(item)
    out.sort(key=lambda x: x["order"])
    return out


def _pilot(p, how):
    return {"status": "connected", "callsign": p.get("callsign", ""), "cid": str(p.get("cid") or ""), "matched_by": how,
            "lat": p.get("latitude"), "lon": p.get("longitude"),
            "altitude": p.get("altitude"), "groundspeed": p.get("groundspeed"),
            "squawk": p.get("transponder"), "flight_plan": _fp(p.get("flight_plan") or {})}


def own_flight(callsign, data, cid="", pos=None):
    """Find you on VATSIM: by your VATSIM ID, then the callsign, then where your plane actually is.

    The position match catches the common case of connecting in vPilot under a different callsign
    than the one in the SimBrief plan. pos is (lat, lon, altitude_ft) from the sim, or None.
    """
    cs = (callsign or "").upper()
    cid = str(cid or "").strip()
    pilots = [p for p in (data.get("pilots") or []) if isinstance(p, dict)]
    if cid:
        for p in pilots:
            if str(p.get("cid") or "") == cid:
                return _pilot(p, "cid")
    if cs:
        for p in pilots:
            if str(p.get("callsign") or "").upper() == cs:
                return _pilot(p, "callsign")
    try:
        lat, lon, alt = (float(x) for x in pos)
    except (TypeError, ValueError):
        lat = None
    if lat is not None:
        near = []
        for p in pilots:
            try:
                d = _nm(lat, lon, float(p["latitude"]), float(p["longitude"]))
                dz = abs(float(p.get("altitude") or 0) - alt)
            except (KeyError, TypeError, ValueError):
                continue
            # VATSIM reports positions every ~15 s, so allow for movement (up to ~2.5 nm at jet speeds).
            if d <= 3 and dz <= 1500:
                near.append((d + dz / 1000, p))
        near.sort(key=lambda t: t[0])
        # Only trust it when one plane clearly fits (a busy gate area can hold several).
        if len(near) == 1 or (len(near) > 1 and near[1][0] - near[0][0] > 1.0):
            return _pilot(near[0][1], "position")
    if cs:
        for p in data.get("prefiles") or []:
            if str(p.get("callsign") or "").upper() == cs:
                return {"status": "prefiled", "callsign": p.get("callsign", ""), "flight_plan": _fp(p.get("flight_plan") or {})}
    if not cs and not cid and lat is None:
        return None
    return {"status": "not found", "callsign": cs}


def _fp(fp):
    return {k: fp.get(src, "") for k, src in [
        ("departure", "departure"), ("arrival", "arrival"), ("alternate", "alternate"),
        ("altitude", "altitude"), ("route", "route"), ("aircraft", "aircraft_short"),
        ("assigned_squawk", "assigned_transponder"), ("remarks", "remarks")]}


def summary(ofp, callsign, cid="", pos=None):
    data = get_data()
    dep, arr, altn = ofp["origin"]["icao"], ofp["destination"]["icao"], ofp["alternate"]["icao"]
    return {
        "updated": data.get("general", {}).get("update_timestamp", ""),
        "departure": airport_atc(dep, data),
        "clearance": clearance_from(dep, data),
        "arrival": airport_atc(arr, data),
        "alternate": airport_atc(altn, data) if altn else None,
        "enroute": route_centers(ofp["route_points"], data),
        "own_flight": own_flight(callsign, data, cid, pos),
    }


# --- live map ---------------------------------------------------------------
def _nm(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    c = math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl)
    return 3440.065 * math.acos(max(-1.0, min(1.0, c)))


def map_layers(center=None, traffic_radius_nm=150, own_callsign="", fresh=False):
    """Everything the live map needs: center polygons, airport controllers, nearby traffic.
    fresh: the Refresh button. VATSIM itself only updates every 15 seconds, so 5 s is as fresh as it gets."""
    data = get_data(5 if fresh else 15)
    centers, airports = [], {}
    for c in data.get("controllers", []):
        if not _is_atc(c):
            continue
        fac = FACILITY.get(c.get("facility"))
        if fac in ("CTR", "FSS"):
            for bid in vatspy.center_boundaries(c["callsign"]):
                feat = vatspy.boundaries.get(bid)
                if feat:
                    centers.append({"type": "Feature", "geometry": feat["geometry"],
                                    "properties": {**_controller(c), "sector": vatspy.fir_name(bid), "fss": fac == "FSS"}})
        elif fac in ("DEL", "GND", "TWR", "APP"):
            icao, apt = _airport_for(c["callsign"])
            if apt:
                a = airports.setdefault(icao, {"icao": icao, "name": apt["name"], "lat": apt["lat"],
                                               "lon": apt["lon"], "controllers": [], "atis": ""})
                a["controllers"].append(_controller(c))
    for at in data.get("atis", []):
        icao, apt = _airport_for(at.get("callsign", ""))
        if icao in airports:
            airports[icao]["atis"] = at.get("atis_code") or "ATIS"

    traffic = []
    for p in (data.get("pilots", []) if center else []):
        if p.get("callsign", "").upper() == own_callsign.upper():
            continue
        lat, lon = p.get("latitude"), p.get("longitude")
        if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
            continue
        if center and _nm(center[0], center[1], lat, lon) > traffic_radius_nm:
            continue
        fp = p.get("flight_plan") or {}
        traffic.append({"callsign": p.get("callsign"), "lat": lat, "lon": lon, "hdg": p.get("heading"),
                        "alt": p.get("altitude"), "gs": p.get("groundspeed"),
                        "type": fp.get("aircraft_short", ""), "dep": fp.get("departure", ""),
                        "arr": fp.get("arrival", "")})
    return {"centers": {"type": "FeatureCollection", "features": centers},
            "airports": list(airports.values()), "traffic": traffic,
            "updated": data.get("general", {}).get("update_timestamp", "")}
