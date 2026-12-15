"""Sample flight and fake live data so you can try SkyBrief (and take screenshots) with no accounts."""
import math
import threading
import time

_FIX = [
    ("KSAN", 32.7336, -117.1897, 0, "apt", "CLB"),
    ("PADRZ", 32.92, -117.02, 9000, "wpt", "CLB"),
    ("JLI", 33.1404, -116.5861, 17000, "vor", "CLB"),
    ("TRM", 33.6283, -116.1601, 28000, "vor", "CRZ"),
    ("TOC", 33.80, -116.10, 41000, "ltlg", "CRZ"),
    ("HEC", 34.7972, -116.4628, 41000, "vor", "CRZ"),
    ("TOD", 35.55, -115.55, 41000, "ltlg", "DSC"),
    ("BLD", 35.9958, -114.8636, 12000, "vor", "DSC"),
    ("KEPEC", 36.0539, -115.0050, 8000, "wpt", "DSC"),
    ("KLAS", 36.0804, -115.1523, 2181, "apt", "DSC"),
]

OFP = {
    "fetch": {"status": "Success"},
    "params": {"units": "lbs"},
    "general": {"icao_airline": "", "flight_number": "601", "initial_altitude": "41000", "costindex": "",
                "route": "PADRZ2 JLI TRM HEC BLD KEPEC3", "air_distance": "268", "avg_temp_dev": "4",
                "avg_wind_dir": "250", "avg_wind_spd": "38", "avg_wind_comp": "22"},
    "origin": {"icao_code": "KSAN", "name": "San Diego Intl", "plan_rwy": "27", "elevation": "17",
               "pos_lat": "32.7336", "pos_long": "-117.1897",
               "metar": "KSAN 111551Z 25008KT 10SM FEW015 SCT250 17/11 A3002"},
    "destination": {"icao_code": "KLAS", "name": "Harry Reid Intl", "plan_rwy": "26L", "elevation": "2181",
                    "pos_lat": "36.0804", "pos_long": "-115.1523",
                    "metar": "KLAS 111556Z 24017G26KT 10SM FEW120 14/M04 A2989"},
    "alternate": {"icao_code": "KONT", "name": "Ontario Intl", "plan_rwy": "26R", "cruise_altitude": "27000",
                  "pos_lat": "34.056", "pos_long": "-117.6012",
                  "metar": "KONT 111553Z 00000KT 3SM BR BKN008 OVC015 13/12 A3004"},
    "aircraft": {"icaocode": "GLEX", "name": "Global 6000", "reg": "N601GX"},
    "atc": {"callsign": "N601GX", "route": "PADRZ2 JLI TRM HEC BLD KEPEC3"},
    "fuel": {"plan_ramp": "9800", "plan_takeoff": "9600", "est_burn": "4300", "plan_landing": "5300",
             "reserve": "2600", "alternate_burn": "1900", "taxi": "200", "contingency": "220", "extra": "580"},
    "weights": {"pax_count": "6", "payload": "1400", "est_zfw": "54100", "est_tow": "63700", "est_ldw": "59400"},
    "times": {"est_time_enroute": "2820"},
    "navlog": {"fix": [
        {"ident": i, "pos_lat": str(la), "pos_long": str(lo), "altitude_feet": str(al), "type": t, "stage": s,
         "is_sid_star": "1" if i in ("PADRZ", "KEPEC") else "0",
         "via_airway": {"PADRZ": "PADRZ2", "KEPEC": "KEPEC3"}.get(i, "DCT")}
        for i, la, lo, al, t, s in _FIX[1:-1]
    ] + [{"ident": "KLAS", "pos_lat": "36.0804", "pos_long": "-115.1523", "altitude_feet": "2181",
          "type": "apt", "stage": "DSC", "is_sid_star": "0", "via_airway": ""}]},
}


def _ctl(cs, fac, freq, name, atis=None):
    return {"callsign": cs, "facility": fac, "frequency": freq, "name": name,
            "text_atis": atis or [f"{name} - sample controller"], "logon_time": _logon(cs)}


def _logon(cs):
    """Demo controllers have been online for a believable while (5 min to about 3 h)."""
    import time, zlib
    mins = 5 + zlib.crc32(cs.encode()) % 175
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - mins * 60))


VATSIM = {
    "general": {"update_timestamp": "sample data"},
    "controllers": [
        _ctl("SAN_GND", 3, "123.900", "San Diego Ground"),
        _ctl("SAN_TWR", 4, "118.300", "Lindbergh Tower"),
        _ctl("LAX_CTR", 6, "132.600", "Los Angeles Center"),
        _ctl("LAS_APP", 5, "125.900", "Las Vegas Approach"),
        _ctl("LAS_TWR", 4, "119.900", "Las Vegas Tower"),
        _ctl("OAK_CTR", 6, "127.800", "Oakland Center"),
        _ctl("ABQ_CTR", 6, "134.600", "Albuquerque Center"),
    ],
    "atis": [
        {"callsign": "KSAN_ATIS", "frequency": "134.800", "atis_code": "D",
         "text_atis": ["SAN DIEGO INFO D. 1551Z. WIND 250 AT 8. VIS 10. FEW 1500. RWY 27 IN USE."]},
        {"callsign": "KLAS_ATIS", "frequency": "132.400", "atis_code": "K",
         "text_atis": ["LAS VEGAS INFO K. WIND 240 AT 17 GUST 26. LANDING RWY 26L AND 26R. DEPARTING 01R."]},
    ],
    "pilots": [
        {"callsign": "N601GX", "latitude": 32.7336, "longitude": -117.1897, "heading": 270, "altitude": 17,
         "groundspeed": 0, "transponder": "4521", "flight_plan": {"aircraft_short": "GLEX", "departure": "KSAN",
         "arrival": "KLAS", "alternate": "KONT", "altitude": "41000", "route": "PADRZ2 JLI TRM HEC BLD KEPEC3"}},
        {"callsign": "SWA2231", "latitude": 32.95, "longitude": -116.9, "heading": 45, "altitude": 14500,
         "groundspeed": 330, "flight_plan": {"aircraft_short": "B38M", "departure": "KSAN", "arrival": "KPHX"}},
        {"callsign": "AAL1840", "latitude": 33.4, "longitude": -117.6, "heading": 310, "altitude": 33000,
         "groundspeed": 470, "flight_plan": {"aircraft_short": "A321", "departure": "KDFW", "arrival": "KLAX"}},
        {"callsign": "N172SP", "latitude": 32.82, "longitude": -117.14, "heading": 180, "altitude": 3500,
         "groundspeed": 105, "flight_plan": {"aircraft_short": "C172", "departure": "KMYF", "arrival": "KSDM"}},
        {"callsign": "UAL511", "latitude": 34.2, "longitude": -116.0, "heading": 60, "altitude": 37000,
         "groundspeed": 480, "flight_plan": {"aircraft_short": "B739", "departure": "KSAN", "arrival": "KDEN"}},
    ],
    "prefiles": [],
}


def _fly(sim):
    """Move a pretend plane along the route so the live map has something to show."""
    pts = [(la, lo, al) for _, la, lo, al, _, _ in _FIX]
    seg, f = 4, 0.3  # start in cruise so the copilot has something to show
    while True:
        a, b = pts[seg], pts[seg + 1]
        lat, lon = a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
        hdg = math.degrees(math.atan2((b[1] - a[1]) * math.cos(math.radians(lat)), b[0] - a[0])) % 360
        sim.state.update(connected=True, error="", data={
            "lat": lat, "lon": lon, "alt": a[2] + (b[2] - a[2]) * f, "alt_agl": a[2] + (b[2] - a[2]) * f - 2000, "hdg": hdg,
            "ias": 250, "gs": 420, "vs": (b[2] - a[2]) * 1.2, "on_ground": False})
        for fn in list(sim.listeners):
            try:
                fn(sim.state["data"])
            except Exception as e:
                print("copilot error:", e)
        f += 0.02
        if f >= 1:
            f, seg = 0.0, (seg + 1) % (len(pts) - 1)
        time.sleep(1)


def _seed_logbook():
    """One finished sample flight, so the Logbook tab has something to show in demo mode."""
    import logbook
    if logbook.list_flights():
        return
    pts = [(la, lo, al) for _, la, lo, al, _, _ in _FIX]
    track, t = [], 0
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        for k in range(10):
            f = k / 10
            alt = a[2] + (b[2] - a[2]) * f
            ias = 140 + min(alt, 10000) / 10000 * 110 + (40 if alt > 10000 else 0) if i < len(pts) - 2 else 140 + alt / 300
            track.append([t, round(a[0] + (b[0] - a[0]) * f, 5), round(a[1] + (b[1] - a[1]) * f, 5), round(alt), round(ias), round(ias * 1.3), 0])
            t += 31
    t0 = time.time() - 3 * 3600
    flight = {"id": time.strftime("%Y%m%d-%H%M%S", time.gmtime(t0)) + "-demo", "t0": t0,
              "takeoff_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0)),
              "landing_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0 + t)),
              "dep": "KSAN", "arr": "KLAS", "planned_arr": "KLAS", "callsign": "N601GX",
              "aircraft": "iniBuilds Global Jet", "route": OFP["general"]["route"], "minutes": round(t / 60),
              "fuel_start_lbs": 9600, "fuel_used_lbs": 4180, "max_alt": 41000, "vatsim": True,
              "atc": ["SAN_TWR", "LAX_CTR", "LAS_APP", "LAS_TWR"], "track": track,
              "events": [{"t": 0, "kind": "Takeoff", "note": "KSAN", "lat": 32.7336, "lon": -117.1897, "alt": 17},
                         {"t": 620, "kind": "Top of climb", "note": "", "lat": 33.8, "lon": -116.1, "alt": 41000},
                         {"t": 1490, "kind": "Warning", "note": "Bank angle, bank angle", "lat": 35.0, "lon": -116.2, "alt": 41000},
                         {"t": 1800, "kind": "Top of descent", "note": "", "lat": 35.55, "lon": -115.55, "alt": 41000},
                         {"t": t - 31, "kind": "Touchdown", "note": "-142 fpm, A", "lat": 36.08, "lon": -115.15, "alt": 2181}],
              "landing": {"rate_fpm": -142, "ias": 128, "tdz_ft": 1380, "centerline_ft": 6.5, "runway": "26L",
                          "stable": True, "grade": "A", "score": 95}}
    logbook.save(flight)


def _seed_ai():
    """Sample radio calls and assistant chat, so the AI screens have something to show."""
    import ai
    import assistant
    import atc_listener
    ai.ready = lambda: {"assistant": True, "listener": True, "voice": True, "speech": True, "any": True, "all": True}
    t = time.time()
    atc_listener.log[:] = [
        {"kind": "atc", "time": "15:58:12", "ts": t - 300, "station": "Los Angeles Center", "status": "read back",
         "text": "November six zero one golf x-ray, descend and maintain flight level two four zero, contact Los Angeles Center one three two point six",
         "items": {"flight_level": 240, "frequency": "132.600"}, "readback": ["flight_level", "frequency"]},
        {"kind": "readback", "time": "15:58:18", "status": "readback correct", "set": ["altitude 24,000", "132.600 in COM1 standby"],
         "text": "Down to flight level two four zero, one three two point six, one golf x-ray", "check": {"flight_level": True, "frequency": True}},
        {"kind": "atc", "time": "16:04:40", "ts": t - 60, "station": "Las Vegas Approach", "status": "readback mismatch",
         "text": "One golf x-ray, descend and maintain one one thousand, expect ILS runway two six left",
         "items": {"altitude_ft": 11000, "approach": "ILS 26L"}, "readback": ["altitude_ft", "approach"]},
        {"kind": "readback", "time": "16:04:46", "status": "check: altitude", "check": {"altitude_ft": False, "approach": True},
         "text": "Down to one zero thousand, expect ILS two six left, one golf x-ray"},
    ]
    assistant.history[:] = [
        {"role": "user", "content": "what's my alternate fuel?", "time": "15:40"},
        {"role": "assistant", "content": '{"say": "1,900 pounds to get to Ontario, and you should land at Vegas with about 5,300.", "commands": []}', "time": "15:40"},
        {"role": "user", "content": "set up the approach and give me heading 260", "time": "16:05"},
        {"role": "assistant", "content": '{"say": "Heading 260, approach armed. Expect the ILS 26L, minimums 2,381 feet.", "commands": ["heading 260", "arm approach"]}', "time": "16:05"},
    ]

    def fake_ask(text, source="chat"):
        assistant.history.append({"role": "user", "content": text, "time": time.strftime("%H:%M")})
        assistant.history.append({"role": "assistant", "time": time.strftime("%H:%M"),
                                  "content": '{"say": "This is demo mode, so I can\'t reach the AI. With your AI keys in Settings, I answer questions like that about your flight.", "commands": []}'})
        return {"say": "demo", "commands": []}
    assistant.ask = fake_ask
    assistant._save = lambda: None


def install(state, vatsim, sim, hoppie):
    state["demo"] = True
    _seed_logbook()
    _seed_ai()
    vatsim.get_data = lambda max_age=15: VATSIM
    hoppie.logon = "demo"
    hoppie._log("in", "KSAN", "telex",
                "CLD 1602 261211 KSAN PDC 412 N601GX CLRD TO KLAS OFF 27 VIA PADRZ2 JLI SQUAWK 4521 "
                "ADT MDT 1620 NEXT FREQ 123.900 ATIS D CLIMB VIA SID EXCEPT MAINT 9000")

    def fake_send(to, type_, packet=""):
        return "ok"
    hoppie._send = fake_send
    hoppie.online_stations = lambda stations: [s for s in stations if s.upper() in ("KSAN", "KLAS")]
    threading.Thread(target=_fly, args=(sim,), daemon=True).start()
