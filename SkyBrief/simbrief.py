"""Fetch and summarize your latest SimBrief OFP."""
import requests

FETCH_URL = "https://www.simbrief.com/api/xml.fetcher.php"


def _num(value, default=0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _one(x):
    """SimBrief sends a section as a list when there's more than one (e.g. several alternates). Use the first."""
    if isinstance(x, list):
        x = next((i for i in x if isinstance(i, dict)), {})
    return x if isinstance(x, dict) else {}


def _hhmm(seconds):
    s = int(_num(seconds))
    return f"{s // 3600:02d}:{(s % 3600) // 60:02d}"


def fetch_raw(username="", userid=""):
    if not username and not userid:
        raise ValueError("Set your SimBrief username (or Pilot ID) in Settings first.")
    params = {"json": "1"}
    if userid:
        params["userid"] = userid
    else:
        params["username"] = username
    r = requests.get(FETCH_URL, params=params, timeout=20)
    try:
        data = r.json()
    except ValueError:
        raise ValueError(f"SimBrief returned an unexpected response (HTTP {r.status_code}).")
    if not isinstance(data, dict):
        raise ValueError("SimBrief returned an unexpected response.")
    status = _one(data.get("fetch")).get("status", "")
    if status != "Success":
        raise ValueError(f"SimBrief: {status or 'unknown error'}")
    return data


def _airport(a):
    a = a or {}
    return {
        "icao": a.get("icao_code", ""),
        "name": a.get("name", ""),
        "runway": a.get("plan_rwy", ""),
        "elevation": a.get("elevation", ""),
        "metar": a.get("metar", ""),
        "taf": a.get("taf", ""),
        "lat": _num(a.get("pos_lat")),
        "lon": _num(a.get("pos_long")),
    }


def summarize(d):
    d = _one(d)
    gen = _one(d.get("general"))
    fuel = _one(d.get("fuel"))
    wts = _one(d.get("weights"))
    times = _one(d.get("times"))
    acft = _one(d.get("aircraft"))
    atc = _one(d.get("atc"))
    units = _one(d.get("params")).get("units", "lbs")

    fixes = _one(d.get("navlog")).get("fix") or []
    if isinstance(fixes, dict):
        fixes = [fixes]
    fixes = [f for f in fixes if isinstance(f, dict)]
    route_points = [
        {
            "ident": f.get("ident", ""),
            "lat": _num(f.get("pos_lat")),
            "lon": _num(f.get("pos_long")),
            "alt": int(_num(f.get("altitude_feet"))),
            "type": f.get("type", ""),
            "stage": f.get("stage", ""),
        }
        for f in fixes
    ]

    origin, dest, altn = _airport(_one(d.get("origin"))), _airport(_one(d.get("destination"))), _airport(_one(d.get("alternate")))
    if origin["lat"] or origin["lon"]:
        route_points.insert(0, {"ident": origin["icao"], "lat": origin["lat"], "lon": origin["lon"], "alt": 0, "type": "apt", "stage": ""})

    callsign = atc.get("callsign") or f"{gen.get('icao_airline', '')}{gen.get('flight_number', '')}"
    cruise_ft = int(_num(gen.get("initial_altitude")))

    return {
        "callsign": callsign,
        "flight_number": f"{gen.get('icao_airline', '')}{gen.get('flight_number', '')}",
        "aircraft": {"type": acft.get("icaocode", ""), "name": acft.get("name", ""), "reg": acft.get("reg", "")},
        "origin": origin,
        "destination": dest,
        "alternate": altn,
        "route": gen.get("route", ""),
        "atc_route": atc.get("route", ""),
        "sid": next((f.get("via_airway", "") for f in fixes if f.get("is_sid_star") == "1" and f.get("stage") == "CLB"), ""),
        "star": next((f.get("via_airway", "") for f in fixes if f.get("is_sid_star") == "1" and f.get("stage") == "DSC"), ""),
        "cruise_altitude": cruise_ft,
        "cruise_fl": f"FL{cruise_ft // 100:03d}" if cruise_ft >= 18000 else f"{cruise_ft} ft",
        "cost_index": gen.get("costindex", ""),
        "isa_dev": int(_num(gen.get("avg_temp_dev"))),
        "avg_wind": {"dir": int(_num(gen.get("avg_wind_dir"))), "spd": int(_num(gen.get("avg_wind_spd"))),
                     "comp": int(_num(gen.get("avg_wind_comp")))},
        "alt_cruise": int(_num(_one(d.get("alternate")).get("cruise_altitude"))),
        "tod": next(({"lat": p["lat"], "lon": p["lon"]} for p in route_points if p["ident"] == "TOD"), None),
        "distance_nm": int(_num(gen.get("air_distance") or gen.get("route_distance"))),
        "ete": _hhmm(times.get("est_time_enroute")),
        "units": units,
        "fuel": {
            "block": int(_num(fuel.get("plan_ramp"))),
            "takeoff": int(_num(fuel.get("plan_takeoff"))),
            "trip": int(_num(fuel.get("est_burn") or fuel.get("enroute_burn"))),
            "landing": int(_num(fuel.get("plan_landing"))),
            "reserve": int(_num(fuel.get("reserve"))),
            "alternate": int(_num(fuel.get("alternate_burn"))),
            "taxi": int(_num(fuel.get("taxi"))),
            "contingency": int(_num(fuel.get("contingency"))),
            "extra": int(_num(fuel.get("extra"))),
        },
        "weights": {
            "pax": int(_num(wts.get("pax_count"))),
            "payload": int(_num(wts.get("payload"))),
            "zfw": int(_num(wts.get("est_zfw"))),
            "tow": int(_num(wts.get("est_tow"))),
            "ldw": int(_num(wts.get("est_ldw"))),
        },
        "route_points": route_points,
    }


def briefing_text(o):
    """Plain-English briefing the copilot can read aloud."""
    f, w, u = o["fuel"], o["weights"], o["units"]
    return (
        f"Briefing for {o['callsign']}, {o['aircraft']['type']}. "
        f"From {o['origin']['icao']} runway {o['origin']['runway'] or 'to be advised'} "
        f"to {o['destination']['icao']} runway {o['destination']['runway'] or 'to be advised'}, "
        f"alternate {o['alternate']['icao'] or 'none'}. "
        f"Cruise {o['cruise_fl']}, distance {o['distance_nm']} miles, time en route {o['ete']}. "
        f"Block fuel {f['block']} {u}, trip {f['trip']}, landing with {f['landing']}. "
        f"Takeoff weight {w['tow']}, landing weight {w['ldw']}. "
        f"{w['pax']} passengers. "
        f"Departure weather: {o['origin']['metar']}. "
        f"Arrival weather: {o['destination']['metar']}."
    )
