"""Works out the phase of flight from the sim and suggests the next thing to do.

Phases: PREFLIGHT, TAXI_OUT, TAKEOFF, CLIMB, CRUISE, DESCENT, APPROACH, LANDED, TAXI_IN
"""
import math
import re
import time

from samples import steady

PHASES = ["PREFLIGHT", "TAXI_OUT", "TAKEOFF", "CLIMB", "CRUISE", "DESCENT", "APPROACH", "LANDED", "TAXI_IN"]
LABEL = {"PREFLIGHT": "Preflight", "TAXI_OUT": "Taxi out", "TAKEOFF": "Takeoff", "CLIMB": "Climb",
         "CRUISE": "Cruise", "DESCENT": "Descent", "APPROACH": "Approach", "LANDED": "Landing roll",
         "TAXI_IN": "Taxi in"}

_state = {"phase": "PREFLIGHT", "airborne_once": False, "since": time.time()}


def _nm(a_lat, a_lon, b_lat, b_lon):
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    c = math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(math.radians(b_lon - a_lon))
    return 3440.065 * math.acos(max(-1.0, min(1.0, c)))


def _set(phase):
    if _state["phase"] != phase:
        _state.update(phase=phase, since=time.time())


def update(d, ofp):
    """Advance the phase from one sim sample. Phases only move forward, so a bump doesn't reset them."""
    d = steady(d, _state.get("last"))
    if not d or d.get("lat") is None:
        return _state["phase"]
    _state["last"] = d
    on_ground, gs, vs = d.get("on_ground"), d.get("gs") or 0, d.get("vs") or 0
    alt = d.get("alt") or 0
    agl = d.get("alt_agl")
    cur = PHASES.index(_state["phase"])
    dest_nm = None
    if ofp and ofp["destination"]["lat"]:
        dest_nm = _nm(d["lat"], d["lon"], ofp["destination"]["lat"], ofp["destination"]["lon"])
    cruise = (ofp or {}).get("cruise_altitude") or 0

    # Only believe "airborne" with proof: clearly off the ground for a few samples in a row. A single odd
    # reading from the sim (or the plane settling as a flight loads) used to make SkyBrief think you'd
    # already flown, so it showed "taxi to the gate" while you were holding short.
    lifted = not on_ground and ((agl is not None and agl > 50) or (agl is None and gs > 60))
    _state["air_samples"] = _state.get("air_samples", 0) + 1 if lifted else 0
    flying = _state["air_samples"] >= 3 or (_state["airborne_once"] and not on_ground)
    if not flying:
        near_origin = False
        if ofp and ofp["origin"].get("lat"):
            near_origin = _nm(d["lat"], d["lon"], ofp["origin"]["lat"], ofp["origin"]["lon"]) < 3 and (dest_nm or 99) > 10
        if _state["airborne_once"] and near_origin and gs > 3 and _state["phase"] in ("LANDED", "TAXI_IN") \
                and _state.get("max_agl", 0) < 500:
            # "Landed" back at the airport you're leaving without ever getting 500 ft up: that wasn't a
            # flight, so start over at taxi-out (or takeoff, if you're already rolling fast).
            _state["airborne_once"] = False
            _state["phase"] = "TAXI_OUT"
        if _state["airborne_once"]:
            _set("LANDED" if gs > 30 else "TAXI_IN")
        elif gs > 40:
            _set("TAKEOFF")
        elif gs > 3:
            _set("TAXI_OUT")
        return _state["phase"]

    if not _state["airborne_once"]:
        _state["airborne_since"] = time.time()
    _state["airborne_once"] = True
    _state["max_agl"] = max(_state.get("max_agl", 0), agl if agl is not None else 0)
    near_dest = dest_nm is not None and dest_nm < 30
    low = (agl if agl is not None else alt) < 4000
    if near_dest and low:
        new = "APPROACH"
    elif vs < -500 and (cur >= PHASES.index("CRUISE") or (dest_nm is not None and dest_nm < 150)):
        new = "DESCENT"
    elif cruise and alt > cruise - 1000 and abs(vs) < 500:
        new = "CRUISE"
    elif vs > 300 or cur < PHASES.index("CLIMB"):
        new = "CLIMB"
    else:
        new = _state["phase"]
    if PHASES.index(new) >= cur or new == "CLIMB" and cur == PHASES.index("TAKEOFF"):
        _set(new)
    return _state["phase"]


def reset():
    _state.update(phase="PREFLIGHT", airborne_once=False, since=time.time(), last=None, air_samples=0, airborne_since=0, max_agl=0)


def _first(ctls, facs):
    for f in facs:
        for c in ctls:
            if c["facility"] == f:
                return c
    return None


def next_action(phase, d, ofp, vat, clearance):
    """Plain-English next step for the current phase."""
    if not ofp:
        return {"title": "Load your flight plan", "detail": "Add your SimBrief username in Settings, then press Refresh plan."}
    o, dest = ofp["origin"], ofp["destination"]
    dep_v = (vat or {}).get("departure") or {}
    arr_v = (vat or {}).get("arrival") or {}
    dep_atis = (dep_v.get("atis") or [{}])[0] if dep_v.get("atis") else {}
    arr_atis = (arr_v.get("atis") or [{}])[0] if arr_v.get("atis") else {}
    us = o["icao"][:1] in ("K", "C", "P")
    sq = (clearance or {}).get("T")

    if phase == "PREFLIGHT":
        if clearance:
            return {"title": f"Cleared to {clearance.get('C') or dest['icao']}",
                    "detail": f"Set squawk {sq or '-'}, altitude {clearance.get('A') or '-'}"
                              + (f", expect {clearance['E']}" if clearance.get("E") else "") + ". "
                              + (f"Call ground on {clearance['G']} for taxi." if clearance.get("G") else "Call ground for pushback and taxi.")}
        c = _first(dep_v.get("controllers") or [], ["DEL", "GND", "TWR", "APP"])
        atis = f" with information {dep_atis.get('code')}" if dep_atis.get("code") else ""
        if dep_atis.get("frequency"):
            pre = f"Listen to {o['icao']} ATIS on {dep_atis['frequency']}, then "
        else:
            pre = ""
        if c:
            return {"title": "Get your IFR clearance", "detail": f"{pre}call {c['name'] or c['callsign']} on {c['frequency']}{atis}."}
        # Nobody at the airport itself: whoever covers it top-down (a nearby Departure/Approach, then the Center).
        top = (vat or {}).get("clearance")
        if top and top.get("frequency"):
            who = top.get("radio_name") or top.get("name") or top.get("callsign")
            return {"title": "Get your IFR clearance",
                    "detail": f"{pre}no one is at {o['icao']} itself, so call {who} ({top.get('callsign', '')}) on {top['frequency']}{atis}. "
                              f"They're covering {o['icao']} top-down."}
        return {"title": "Get your IFR clearance", "detail": f"{pre}no ATC is online at or covering {o['icao']}. Fly your filed route and announce on UNICOM 122.800."}
    if phase == "TAXI_OUT":
        return {"title": f"Taxi to runway {o['runway'] or ''}".strip(),
                "detail": "Before-takeoff checklist, transponder on" + (f" ({sq})" if sq else "") + ", lights set."}
    if phase == "TAKEOFF":
        return {"title": "Takeoff", "detail": f"Runway {o['runway'] or ''}. Positive rate, gear up. Follow the {ofp.get('sid') or 'departure'}."}
    if phase == "CLIMB":
        alt = (d or {}).get("alt") or 0
        if us and alt < 18000:
            return {"title": "Climbing", "detail": f"Passing 18,000 ft, set the altimeter to standard (29.92). Cruise {ofp['cruise_fl']}."}
        return {"title": "Climbing", "detail": f"Cruise altitude {ofp['cruise_fl']}. Check fuel against the plan at top of climb."}
    if phase == "CRUISE":
        tod = ofp.get("tod")
        if tod and d and d.get("lat") is not None:
            n = _nm(d["lat"], d["lon"], tod["lat"], tod["lon"])
            return {"title": f"Top of descent in {n:.0f} nm",
                    "detail": f"Before then: get the {dest['icao']} ATIS"
                              + (f" (info {arr_atis.get('code')}, {arr_atis.get('frequency')})" if arr_atis.get("code") else "")
                              + f", set up runway {dest['runway'] or ''} via {ofp.get('star') or 'the arrival'}, brief the approach."}
        return {"title": "Cruise", "detail": f"Brief the arrival into {dest['icao']}: runway {dest['runway'] or '?'}, {ofp.get('star') or 'arrival'}."}
    if phase == "DESCENT":
        c = _first(arr_v.get("controllers") or [], ["APP", "TWR"])
        tail = f" Expect {c['callsign']} on {c['frequency']}." if c else ""
        return {"title": "Descending", "detail": f"Passing 18,000 ft, set local altimeter. Speed 250 kt below 10,000 ft.{tail}" if us
                else f"Set local altimeter at the transition level.{tail}"}
    if phase == "APPROACH":
        c = _first(arr_v.get("controllers") or [], ["TWR"])
        tail = f" Tower: {c['callsign']} {c['frequency']}." if c else ""
        return {"title": f"Approach runway {dest['runway'] or ''}".strip(), "detail": f"Gear down, landing flaps, landing checklist.{tail}"}
    if phase == "LANDED":
        return {"title": "Landing roll", "detail": "Reversers, brakes, and exit the runway when slow."}
    return {"title": "Taxi to the gate", "detail": "After-landing checklist: lights, flaps up, transponder standby."}


def status(d, ofp, vat, clearance):
    phase = update(d, ofp)
    return {"phase": phase, "label": LABEL[phase], "index": PHASES.index(phase),
            "phases": [LABEL[p] for p in PHASES], "since": _state["since"],
            "next": next_action(phase, d, ofp, vat, clearance)}


def parse_clearance(text):
    """Pull CRAFT items out of a text clearance (PDC). Handles the classic "CLRD TO KLAS VIA ..." style and the
    vNAS / VATSIM style: "FLIGHT N325E KVNY KSAN | SF50 BEACON 4622 | <route> | MAINTAIN 4000 | EXP 17000 ...".
    C clearance limit, R route (or SID), A initial altitude, E expected altitude, F frequency, T squawk, G ground freq."""
    u = re.sub(r"\s+", " ", (text or "").upper())
    vnas = re.search(r"\bFLIGHT\s+[A-Z0-9]{2,8}\s+([A-Z]{4})\s+([A-Z]{4})\b", u)
    if not (re.search(r"CLRD|CLEARED|PDC|CLR TO", u) or vnas):
        return None

    def g(rx):
        m = re.search(rx, u)
        return m.group(1).strip() if m else ""
    out = {"C": g(r"(?:CLRD|CLEARED)\s+TO\s+(\w{3,4})") or (vnas.group(2) if vnas else ""),
           "R": g(r"VIA\s+([A-Z0-9]+)"),
           "A": g(r"(?:MAINT(?:AIN)?|CLIMB(?: AND MAINTAIN)?|CLB TO|ALT)\s+(?:FL)?\s*(\d{3,5})"),
           "E": g(r"\bEXP(?:ECT)?\s+(?:FL\s*)?(\d{3,5})"),
           "F": g(r"(?:NEXT FREQ|DEP(?:ARTURE)? FREQ(?:UENCY)?|FREQ(?:UENCY)?)\s+(?:IS\s+|ON\s+)?(\d{3}\.\d{1,3})"),
           "T": g(r"\b(?:SQUAWK|SQK|SQ|XPDR|XPNDR|TRANSPONDER|SSR|BEACON|BCN)\s+(?:CODE\s+)?([0-7]{4})\b"),
           "G": g(r"\bCTC\s+(?:GND|GROUND|DEL|CLNC|RAMP)[A-Z ]{0,16}?\s+(?:ON\s+)?(\d{3}\.\d{1,3})")}
    if not out["F"]:
        out["F"] = g(r"\bCTC\s+(?!GND|GROUND|RAMP)[A-Z ]{0,24}?\s+(?:ON\s+)?(\d{3}\.\d{1,3})")
    if vnas:
        # The route is the "|"-separated part that starts at the departure airport (or the first fix) and
        # ends at the destination: "KVNY TWINE V518 KIMMO ... MZB KSAN".
        dep, dest = vnas.group(1), vnas.group(2)
        for part in u.split("|"):
            words = part.split()
            if len(words) >= 2 and words[-1] == dest and not any(w in ("FLIGHT", "MAINTAIN", "EXP", "CTC") for w in words):
                if words[0] == dep:
                    words = words[1:]
                out["R"] = " ".join(words[:-1])
                break
    return out
