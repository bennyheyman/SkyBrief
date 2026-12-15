"""Live link to MSFS through SimConnect: reads the aircraft state and sends commands.

Uses the 'SimConnect' Python package (pip install SimConnect). If it isn't
installed or the sim isn't running, the app still works; the copilot and map
just wait for the sim.
"""
import logging
import math
import queue
import threading
import time

from samples import steady

state = {"connected": False, "error": "", "data": {}, "aircraft": ""}
_events = queue.Queue()
listeners = []  # functions called with each new data sample (copilot, safety watch)

# name in SkyBrief -> SimConnect variable (units as defined by the Python library)
_VARS = {
    "lat": "PLANE_LATITUDE",
    "lon": "PLANE_LONGITUDE",
    "alt": "PLANE_ALTITUDE",
    "alt_agl": "PLANE_ALT_ABOVE_GROUND",
    "radio_alt": "RADIO_HEIGHT",
    "hdg": "PLANE_HEADING_DEGREES_TRUE",     # radians
    "bank": "PLANE_BANK_DEGREES",            # radians
    "ias": "AIRSPEED_INDICATED",             # knots
    "gs": "GROUND_VELOCITY",                 # knots
    "vs": "VERTICAL_SPEED",                  # feet per minute
    "on_ground": "SIM_ON_GROUND",
    "overspeed": "OVERSPEED_WARNING",
    "stall": "STALL_WARNING",
    "flaps_index": "FLAPS_HANDLE_INDEX",
    "flaps_positions": "FLAPS_NUM_HANDLE_POSITIONS",
    "gear_down": "GEAR_HANDLE_POSITION",
    "spoilers": "SPOILERS_HANDLE_POSITION",   # 0..1
    "ap_alt": "AUTOPILOT_ALTITUDE_LOCK_VAR",
    "ap_spd": "AUTOPILOT_AIRSPEED_HOLD_VAR",
    "ap_appr": "AUTOPILOT_APPROACH_HOLD",
    "loc_dev": "NAV_CDI:1",                  # +/-127 full scale
    "gs_dev": "NAV_GSI:1",                   # +/-119 full scale
    "has_loc": "NAV_HAS_LOCALIZER:1",
    "dh": "DECISION_HEIGHT",
    "da": "DECISION_ALTITUDE_MSL",
    "fuel_lbs": "FUEL_TOTAL_QUANTITY_WEIGHT",
    "reverser": "TURB_ENG_REVERSE_NOZZLE_PERCENT:1",
    "throttle": "GENERAL_ENG_THROTTLE_LEVER_POSITION:1",
    "parking_brake": "BRAKE_PARKING_POSITION",
    "baro_hg": "KOHLSMAN_SETTING_HG",
    "squawk": "TRANSPONDER_CODE:1",
    "landing_lights": "LIGHT_LANDING",
    "taxi_lights": "LIGHT_TAXI",
    "strobes": "LIGHT_STROBE",
    "seatbelts": "CABIN_SEATBELTS_ALERT_SWITCH",
    "ap_master": "AUTOPILOT_MASTER",
    "at_arm": "AUTOPILOT_THROTTLE_ARM",
    "com1": "COM_ACTIVE_FREQUENCY:1",        # MHz
    "com2": "COM_ACTIVE_FREQUENCY:2",
    "com1_stby": "COM_STANDBY_FREQUENCY:1",
    "com2_stby": "COM_STANDBY_FREQUENCY:2",
    "hdg_bug": "AUTOPILOT_HEADING_LOCK_DIR",  # degrees
    "ap_vs": "AUTOPILOT_VERTICAL_HOLD_VAR",   # feet per minute
    "ap_nav": "AUTOPILOT_NAV1_LOCK",
    "ap_flc": "AUTOPILOT_FLIGHT_LEVEL_CHANGE",
    "gear_retractable": "IS_GEAR_RETRACTABLE",
}


def send(event, value=0):
    """Queue a SimConnect event, e.g. send("GEAR_UP") or send("HEADING_BUG_SET", 270)."""
    _events.put((event, int(value)))
    return state["connected"]


def _sample(aq):
    d = {}
    for k, v in _VARS.items():
        try:
            d[k] = aq.get(v)
        except Exception:
            d[k] = None
    if d["lat"] is None:
        raise ConnectionError("sim stopped sending data")
    for k, v in d.items():   # numbers only: a variable can come back as bytes or garbage while the sim loads
        if isinstance(v, (bytes, str)) or (isinstance(v, float) and v != v):
            d[k] = None
    for k in ("hdg", "bank"):
        d[k] = math.degrees(d[k] or 0)
    d["hdg"] %= 360
    for k in ("on_ground", "overspeed", "stall", "gear_down", "ap_appr", "has_loc", "parking_brake", "landing_lights",
              "taxi_lights", "strobes", "seatbelts", "ap_master", "at_arm", "ap_nav", "ap_flc"):
        d[k] = bool(d[k])
    return d


def _loop():
    try:
        from SimConnect import SimConnect, AircraftRequests
        from SimConnect.EventList import Event
    except ImportError:
        state["error"] = "SimConnect package not installed (pip install SimConnect)"
        return
    # the SimConnect library logs every unanswered request as an ERROR; that's normal while no flight is loaded
    logging.getLogger("SimConnect").setLevel(logging.CRITICAL)
    while True:
        sm = None
        try:
            sm = SimConnect()
            aq = AircraftRequests(sm, _time=200)
            cache = {}
            # Only "connected" once a flight is actually sending data (not at the main menu, or a leftover MSFS process).
            if aq.get("PLANE_LATITUDE") is None:
                raise ConnectionError("no flight loaded yet")
            state.update(connected=True, error="")
            try:
                t = aq.get("TITLE")
                state["aircraft"] = t.decode(errors="replace") if isinstance(t, bytes) else str(t or "")
            except Exception:
                state["aircraft"] = ""
            while True:
                d = steady(_sample(aq), state.get("data"))
                state["data"] = d
                for fn in list(listeners):
                    try:
                        fn(d)
                    except Exception:  # a copilot bug must never stop the sim link
                        logging.exception("Copilot error")
                while not _events.empty():
                    name, value = _events.get_nowait()
                    ev = cache.get(name) or cache.setdefault(name, Event(name.encode(), sm))
                    ev(value)
                time.sleep(0.25)
        except Exception as e:
            msg = str(e) or type(e).__name__
            state.update(connected=False, error="Waiting for MSFS: start a flight and SkyBrief connects by itself."
                         + ("" if "no flight" in msg else f" ({msg})"))
            if sm is not None:
                try:
                    sm.exit()
                except Exception:
                    pass
            time.sleep(5)


def start():
    threading.Thread(target=_loop, daemon=True).start()
