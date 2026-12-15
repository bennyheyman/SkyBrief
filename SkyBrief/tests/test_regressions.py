"""Bugs found by the stress test (tools/stress.py). Each one stays fixed."""
import io
import json
import os
import zipfile

import atc_listener as A
import checklists
import copilot
import wx


def test_metar_visibility_forms():
    assert wx.decode("KXYZ 1 1/2SM OVC020 10/09 A2992")["category"] == "IFR"      # was read as 1/2 mile -> LIFR
    assert "more than 6" in " ".join(wx.decode("KXYZ P6SM FEW250 20/10 A3004")["lines"])
    assert wx.decode("EGXX 0800 OVC004/// 10/10 Q1001")["category"] == "LIFR"     # AUTO cloud groups end in ///


def test_callsigns():
    assert A.addressed_to_us("delta six five five, contact socal", "DAL655")         # 'delta' is also the letter D
    assert A.addressed_to_us("southwest twelve thirty four, descend", "SWA1234")     # ATC group form
    assert A.addressed_to_us("lufthansa twenty eight sixty five, climb", "DLH2865")
    assert not A.addressed_to_us("qantas one five zero eight three, squawk", "QFA1508")   # a longer flight number
    assert not A.addressed_to_us("delta one two three, turn left", "DAL12")
    assert A.addressed_to_us("turn left heading two seven zero, seven six papa", "N176P")  # pause separates numbers
    assert not A.addressed_to_us("five zero one golf x-ray, climb", "N601GX")


def test_readback_runways_and_levels():
    assert A.check_readback({"runway": "28L"}, ["runway"], "runway 28L, delta 655")["runway"]
    assert A.check_readback({"runway": "08"}, ["runway"], "runway 8")["runway"]
    assert not A.check_readback({"runway": "26L"}, ["runway"], "runway two six right")["runway"]
    assert A.check_readback({"altitude_ft": 35000}, ["altitude_ft"], "climb flight level three five zero")["altitude_ft"]


def test_clearance_formats():
    c = copilot.parse_clearance("CLRD TO KLAS VIA PADRZ2 MAINT 7000 DEP FREQ IS 124.350 XPDR 4521")
    assert c["F"] == "124.350" and c["T"] == "4521" and c["A"] == "7000"


def test_checklist_lowercase_phase_and_dashes():
    got = checklists.from_text("## Approach | approach\nEngine 1 - start switch - ON\n## Shutdown | final\nBattery - OFF")
    assert got[0]["phase"] == "APPROACH" and got[0]["items"] == [["Engine 1 - start switch", "ON"]]
    assert got[1]["name"] == "Shutdown | final" and got[1]["phase"] == "PREFLIGHT"


def test_sim_dropouts_dont_crash():
    import callouts
    import logbook
    cp, rec = callouts.Copilot(), logbook.Recorder()
    good = dict(lat=32.7, lon=-117.2, alt=500, alt_agl=480, radio_alt=480, ias=150, gs=150, vs=-700, on_ground=False, hdg=270, bank=0)
    for d in (good, dict(good, alt=None, ias=float("nan"), vs=None, on_ground=None), dict(good, radio_alt=b"\x00")):
        cp.update(d)
        copilot.update(d, None)
        rec.update(d)


def test_damaged_settings_file_still_starts(tmp_path):
    import app
    p = app.CONFIG_PATH
    with open(p, "w") as f:
        f.write('{"simbrief_user": "pi')
    cfg = app.load_config()
    assert cfg["volume"] == app.DEFAULTS["volume"] and os.path.exists(p + ".broken")
    os.remove(p + ".broken")
    with open(p, "w") as f:
        json.dump({"volume": "loud", "voice_on": "yes", "simbrief_user": ["x"], "ptt_button": 2}, f)
    cfg = app.load_config()
    assert cfg["volume"] == 80 and cfg["voice_on"] is True and cfg["simbrief_user"] == "" and cfg["ptt_button"] == 2
    os.remove(p)


def test_bad_request_bodies_are_not_server_errors():
    import app
    c = app.app.test_client()
    for path in ("/api/copilot/command", "/api/checklist/tick", "/api/ptt/bind", "/api/settings", "/api/acars/telex"):
        for raw in ('"gear down"', "[1,2]", "{not json", "null", '{"text": 5, "id": [], "volume": "x"}'):
            r = c.post(path, data=raw, content_type="application/json", headers={"X-SkyBrief": "1"})
            assert r.status_code < 500, (path, raw, r.status_code)


def test_damaged_update_never_installs(monkeypatch, tmp_path):
    import account
    (tmp_path / "app.py").write_text("OLD")

    class R:
        def __init__(self, js=None, content=b""):
            self._js, self.content = js, content

        def json(self):
            return self._js
    import hashlib
    blob = b"not a zip"
    monkeypatch.setattr(account, "HERE", str(tmp_path))
    monkeypatch.setattr(account.requests, "get", lambda url, **k: R({"version": "99.0", "url": "u", "sha256": hashlib.sha256(blob).hexdigest()}, blob))
    assert account.check_and_update() is False and (tmp_path / "app.py").read_text() == "OLD"
    monkeypatch.setattr(account.requests, "get", lambda url, **k: R([1, 2]))
    assert account.check_and_update() is False
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("README.md", "no app.py in here")
    blob = buf.getvalue()
    monkeypatch.setattr(account.requests, "get", lambda url, **k: R({"version": "99.0", "url": "u", "sha256": hashlib.sha256(blob).hexdigest()}, blob))
    assert account.check_and_update() is False and (tmp_path / "app.py").read_text() == "OLD"


def test_damaged_exe_xml_left_alone(tmp_path, monkeypatch):
    import msfs_setup
    d = tmp_path / "cfg"
    d.mkdir()
    (d / "UserCfg.opt").write_text(f'InstalledPackagesPath "{tmp_path}"\n')
    (d / "exe.xml").write_text("<SimBase.Document><Launch.Addon><Name>Broken")
    monkeypatch.setattr(msfs_setup, "config_dirs", lambda: [str(d)])
    try:
        msfs_setup.autostart(True)
        raise AssertionError("expected SetupError")
    except msfs_setup.SetupError as e:
        assert "damaged" in str(e)
    assert (d / "exe.xml").read_text() == "<SimBase.Document><Launch.Addon><Name>Broken"


def test_offline_airport_lookup_doesnt_crash(monkeypatch):
    import logbook
    import vatspy
    monkeypatch.setattr(vatspy, "_loaded", False)
    monkeypatch.setattr(vatspy, "_load", lambda: (_ for _ in ()).throw(ConnectionError("offline")))
    vatspy._failed_at[0] = 0
    assert logbook.nearest_airport(32.7, -117.2) is None
    assert vatspy.center_boundaries("LAX_CTR") == [] and vatspy.firs_along([(32, -117)]) == []


def test_clearance_goes_to_whoever_covers_the_airport(monkeypatch, tmp_path):
    import vatsim
    import vatspy
    monkeypatch.setattr(vatspy, "_loaded", True)
    monkeypatch.setattr(vatspy, "airports", {
        "KVNY": {"name": "Van Nuys", "lat": 34.2098, "lon": -118.49, "iata": "VNY", "fir": "KZLA"},
        "KLAX": {"name": "Los Angeles Intl", "lat": 33.9425, "lon": -118.4081, "iata": "LAX", "fir": "KZLA"},
        "KSFO": {"name": "San Francisco Intl", "lat": 37.619, "lon": -122.375, "iata": "SFO", "fir": "KZOA"}})
    box = {"type": "Feature", "properties": {"id": "KZLA"}, "geometry": {"type": "Polygon",
           "coordinates": [[[-121, 32], [-114, 32], [-114, 37.5], [-121, 37.5], [-121, 32]]]}}
    monkeypatch.setattr(vatspy, "boundaries", {"KZLA": box})
    monkeypatch.setattr(vatspy, "_bbox", {"KZLA": (-121, 32, -114, 37.5)})
    monkeypatch.setattr(vatspy, "_fir_by_prefix", {"LAX": ["KZLA"], "KZLA": ["KZLA"]})
    monkeypatch.setattr(vatspy, "_fir_names", {"KZLA": "Los Angeles"})
    monkeypatch.setattr(vatsim, "_iata", {})

    def c(cs, fac, f="133.000"):
        return {"callsign": cs, "facility": fac, "frequency": f, "name": "Jane Controller"}
    ctr, app_, twr, gnd = c("LAX_CTR", 6, "125.800"), c("LAX_APP", 5, "124.300"), c("VNY_TWR", 4, "119.300"), c("VNY_GND", 3, "121.700")
    sfo = c("SFO_TWR", 4)
    pick = lambda *cs: vatsim.clearance_from("KVNY", {"controllers": list(cs)})  # noqa: E731
    assert pick(ctr, sfo)["radio_name"] == "Los Angeles Center"            # only LA Center on: ask the Center
    assert pick(ctr, app_)["radio_name"] == "Los Angeles Approach"         # approach nearby comes before Center
    assert pick(ctr, app_, twr)["radio_name"] == "Van Nuys Tower"          # local controller first
    assert pick(ctr, twr, gnd)["radio_name"] == "Van Nuys Ground"          # Ground before Tower
    assert pick(sfo) is None                                               # nobody covers Van Nuys: Unicom
    assert "Jane" not in pick(ctr)["radio_name"]                           # never the controller's own name


def test_hoppie_station_from_controller_notes():
    from vatsim import hoppie_station as h
    assert h("PDC via Hoppie: KLAX") == "KLAX"
    assert h("CPDLC logon KZLA. Stream at twitch.tv/atcguy") == "KZLA"
    assert h("PDC available via Hoppie, use KSAN") == "KSAN"
    assert h("For PDC use code KVNY please") == "KVNY"
    assert h("Stream me on twitch!") == "" and h("Feedback at vatusa.net") == ""


def test_vatsim_finds_you_under_another_callsign():
    import vatsim
    data = {"pilots": [
        {"callsign": "N601GX", "cid": 1234567, "latitude": 32.7336, "longitude": -117.1897, "altitude": 30, "flight_plan": {}},
        {"callsign": "SWA123", "cid": 7654321, "latitude": 32.80, "longitude": -117.30, "altitude": 5000, "flight_plan": {}},
    ], "prefiles": []}
    # Plan says GLF601 but you connected as N601GX: found by where your plane is.
    me = vatsim.own_flight("GLF601", data, "", (32.7338, -117.1899, 25))
    assert me["status"] == "connected" and me["callsign"] == "N601GX" and me["matched_by"] == "position"
    # Your VATSIM ID wins over everything.
    assert vatsim.own_flight("GLF601", data, "7654321", None)["callsign"] == "SWA123"
    # Exact callsign still works, and nothing near you means not found.
    assert vatsim.own_flight("SWA123", data)["matched_by"] == "callsign"
    assert vatsim.own_flight("GLF601", data, "", (40.0, -100.0, 3000))["status"] == "not found"
    # Two planes parked side by side: don't guess.
    data["pilots"].append({"callsign": "N999X", "cid": 1, "latitude": 32.7337, "longitude": -117.1898, "altitude": 30})
    assert vatsim.own_flight("GLF601", data, "", (32.7338, -117.1899, 25))["status"] == "not found"
    # Odd data doesn't crash it.
    assert vatsim.own_flight("X", {"pilots": [None, {"latitude": "bad"}]}, "", ("a", 1, 2))["status"] == "not found"


def test_top_down_from_split_departure_and_copilot_uses_it():
    import vatsim, vatspy, copilot
    vatspy.airports.clear(); vatsim._iata.clear()
    vatspy.airports.update({"KLAX": {"name": "Los Angeles Intl", "lat": 33.9425, "lon": -118.408, "iata": "LAX", "fir": "KZLA", "aliases": ["SCT"]},
                            "KVNY": {"name": "Van Nuys", "lat": 34.2098, "lon": -118.4898, "iata": "VNY", "fir": "KZLA"}})
    vatspy._loaded = True if hasattr(vatspy, "_loaded") else None
    orig = vatspy.available
    vatspy.available = lambda: True
    try:
        assert vatsim._airport_for("LAX_S_DEP")[0] == "KLAX" and vatsim._airport_for("SCT_APP")[0] == "KLAX"
        data = {"controllers": [{"callsign": "LAX_S_DEP", "facility": 5, "frequency": "125.200", "name": "x", "text_atis": []}], "atis": []}
        c = vatsim.clearance_from("KVNY", data)
        assert c["callsign"] == "LAX_S_DEP"
        ofp = {"origin": {"icao": "KVNY", "runway": "16R"}, "destination": {"icao": "KLAS"}}
        step = copilot.next_action("PREFLIGHT", {}, ofp, {"departure": {"controllers": [], "atis": []}, "clearance": c}, None)
        assert "125.200" in step["detail"] and "UNICOM" not in step["detail"]
    finally:
        vatspy.available = orig
        vatspy.airports.clear(); vatsim._iata.clear()


def test_vatsim_text_clearance_format():
    import copilot
    t = ("[16:15:45] LAX_25_CTR: ACARS BEGIN 16:16 | TEXT MSG | FLIGHT N325E KVNY KSAN | SF50 BEACON 4622 | "
         "KVNY TWINE V518 KIMMO V459 SLI ALBAS CARDI MZB KSAN | MAINTAIN 4000 | EXP 17000 5 MINUTES AFT DEP | "
         "DEP FREQ ---- | CTC GND CTRL ON 126.525 WHEN READY FOR TAXI | END OF MESSAGE | ACARS END")
    c = copilot.parse_clearance(t)
    assert c == {"C": "KSAN", "R": "TWINE V518 KIMMO V459 SLI ALBAS CARDI MZB", "A": "4000", "E": "17000",
                 "F": "", "T": "4622", "G": "126.525"}
    step = copilot.next_action("PREFLIGHT", {}, {"origin": {"icao": "KVNY"}, "destination": {"icao": "KSAN"}}, {}, c)
    assert "4622" in step["detail"] and "126.525" in step["detail"] and "17000" in step["detail"]
    old = copilot.parse_clearance("KSAN PDC 412 N601GX CLRD TO KLAS OFF 27 VIA PADRZ2 JLI SQUAWK 4521 NEXT FREQ 123.900 MAINT 9000")
    assert old["C"] == "KLAS" and old["T"] == "4521" and old["F"] == "123.900" and old["A"] == "9000"


def test_phase_not_fooled_by_a_glitch_before_takeoff():
    import copilot
    copilot.reset()
    ofp = {"origin": {"lat": 34.2098, "lon": -118.4898}, "destination": {"lat": 32.7336, "lon": -117.1897}, "cruise_altitude": 17000}
    ground = {"lat": 34.2098, "lon": -118.4898, "alt": 800, "alt_agl": 0, "vs": 0}
    copilot.update(dict(ground, on_ground=True, gs=12), ofp)
    assert copilot._state["phase"] == "TAXI_OUT"
    # One bad sample saying "not on the ground" while taxiing (or the plane settling as the flight loads)
    copilot.update(dict(ground, on_ground=False, gs=12, alt_agl=2), ofp)
    copilot.update(dict(ground, on_ground=True, gs=0), ofp)          # holding short
    assert copilot._state["phase"] == "TAXI_OUT" and not copilot._state["airborne_once"]
    # The real takeoff: roll, lift off, climb
    copilot.update(dict(ground, on_ground=True, gs=90), ofp)
    assert copilot._state["phase"] == "TAKEOFF"
    for agl in (20, 120, 300, 600):
        copilot.update(dict(ground, on_ground=False, gs=130, alt_agl=agl, alt=800 + agl, vs=2000), ofp)
    assert copilot._state["phase"] == "CLIMB"


def test_phase_recovers_if_it_already_thought_we_landed_at_the_origin():
    import copilot, time
    copilot.reset()
    ofp = {"origin": {"lat": 34.2098, "lon": -118.4898}, "destination": {"lat": 32.7336, "lon": -117.1897}, "cruise_altitude": 17000}
    copilot._state.update(phase="TAXI_IN", airborne_once=True, airborne_since=time.time() - 3600, max_agl=0)
    copilot.update({"lat": 34.2099, "lon": -118.4897, "alt": 800, "alt_agl": 0, "vs": 0, "on_ground": True, "gs": 10}, ofp)
    assert copilot._state["phase"] == "TAXI_OUT"


def test_commands_are_confirmed_against_the_sim():
    import commands
    data = {"hdg_bug": 270, "ap_alt": 4000, "gear_down": True, "flaps_positions": 3, "flaps_index": 1, "squawk": 1200, "com1_stby": 121.5}
    r = commands.parse("heading two five zero", data)
    checks = commands.expected_checks(r.events, data)
    assert commands.confirm(checks, timeout=0, get=lambda: dict(data, hdg_bug=250)) == (True, "")
    ok, why = commands.confirm(checks, timeout=0, get=lambda: data)
    assert not ok and "heading bug shows 270" in why
    for phrase, after in [("gear up", {"gear_down": False}), ("squawk four six two two", {"squawk": 4622}),
                          ("climb and maintain one one thousand", {"ap_alt": 11000}),
                          ("tune one two six point five two five com1 standby", {"com1_stby": 126.525})]:
        r = commands.parse(phrase, data)
        checks = commands.expected_checks(r.events, data)
        assert checks, phrase
        assert commands.confirm(checks, timeout=0, get=lambda: dict(data, **after))[0], phrase
        assert not commands.confirm(checks, timeout=0, get=lambda: data)[0], phrase


def test_gear_up_at_positive_rate_and_confirmed(monkeypatch):
    import callouts, sim, voice
    sent, said = [], []
    monkeypatch.setattr(sim, "send", lambda e, v=0: sent.append(e))
    monkeypatch.setattr(voice, "say", lambda t, *a, **k: said.append(t))
    pilot = callouts.pilot
    pilot.reset_flight()
    base = {"lat": 34.2, "lon": -118.49, "alt": 800, "alt_agl": 0, "radio_alt": 0, "hdg": 344, "bank": 0, "vs": 0,
            "flaps_index": 1, "flaps_positions": 3, "gear_down": True, "gear_retractable": True, "throttle": 100}
    pilot.update(dict(base, on_ground=True, ias=95, gs=95))
    pilot.update(dict(base, on_ground=False, ias=110, gs=110, alt_agl=60, radio_alt=60, alt=860, vs=1500))
    assert "GEAR_UP" in sent and any("Positive rate, gear up" in t for t in said)
    pilot.update(dict(base, on_ground=False, ias=120, gs=120, alt_agl=200, radio_alt=200, alt=1000, vs=1500, gear_down=False))
    assert "Gear is up" in said



def test_takeoff_roll_not_called_landing_after_a_stale_glitch():
    import copilot, time
    copilot.reset()
    ofp = {"origin": {"lat": 34.2098, "lon": -118.4898}, "destination": {"lat": 32.7336, "lon": -117.1897}, "cruise_altitude": 17000}
    copilot._state.update(phase="TAXI_IN", airborne_once=True, airborne_since=time.time() - 3600, max_agl=0)
    pos = {"lat": 34.2, "lon": -118.4897, "alt": 800, "alt_agl": 0, "vs": 0, "on_ground": True}
    copilot.update(dict(pos, gs=8), ofp)
    copilot.update(dict(pos, gs=70), ofp)
    assert copilot._state["phase"] == "TAKEOFF"
    # but after a real flight, landing back at the origin is still a landing
    copilot._state.update(phase="APPROACH", airborne_once=True, max_agl=6000)
    copilot.update(dict(pos, gs=110), ofp)
    assert copilot._state["phase"] == "LANDED"


def test_eighty_knots_without_a_throttle_reading(monkeypatch):
    import callouts, voice
    said = []
    monkeypatch.setattr(voice, "say", lambda t, *a, **k: said.append(t))
    pilot = callouts.pilot
    pilot.reset_flight()
    base = {"lat": 34.2, "lon": -118.49, "alt": 800, "alt_agl": 0, "radio_alt": 0, "hdg": 344, "bank": 0, "vs": 0,
            "on_ground": True, "gear_down": True, "throttle": None}
    for ias in (40, 60, 75, 85):
        pilot.update(dict(base, ias=ias, gs=ias))
    assert "Eighty knots" in said
    # slowing down through 80 on a landing roll never calls it
    said.clear(); pilot.reset_flight()
    for ias in (110, 90, 70):
        pilot.update(dict(base, ias=ias, gs=ias))
    assert "Eighty knots" not in said


def test_radio_and_grouped_numbers_as_people_say_them():
    import commands
    for phrase in ("tune com one stand by one two two point eight zero zero", "tune com one standby one twenty two point eight",
                   "tune comm one stand by 122.8"):
        r = commands.parse(phrase)
        assert r.ok and r.events == [("COM_STBY_RADIO_SET_HZ", 122_800_000)], phrase
    assert commands.parse("speed two fifty").events == [("AP_SPD_VAR_SET", 250)]
    assert commands.parse("speed one forty").events == [("AP_SPD_VAR_SET", 140)]
    assert commands.parse("climb and maintain one one thousand").events[0] == ("AP_ALT_VAR_SET_ENGLISH", 11000)


def test_logbook_status_remarks_and_flights_that_end_in_the_air(tmp_path, monkeypatch):
    import logbook
    monkeypatch.setattr(logbook, "DIR", str(tmp_path))
    rec = logbook.Recorder()
    rec.ctx["ofp"] = {"origin": {"icao": "KVNY"}, "destination": {"icao": "KSAN"}, "route": "TWINE V518 KIMMO"}
    base = {"lat": 34.2, "lon": -118.49, "alt": 800, "ias": 0, "gs": 0, "vs": 0, "fuel_lbs": 1800}
    rec.update(dict(base, on_ground=True))
    rec.update(dict(base, on_ground=False, ias=110, gs=110, vs=1500, alt=1500))
    assert rec.flight
    f = rec.abort("Stopped for a Safe Return autoland test")
    assert f["status"] == "incomplete" and "Safe Return" in f["remarks"] and rec.flight is None
    listed = logbook.list_flights()[0]
    assert listed["status"] == "incomplete" and listed["planned_arr"] == "KSAN"
    g = logbook.update_flight(f["id"], status="diverted", remarks="Amended: direct MZB, cruise 11,000")
    assert g["status"] == "diverted" and "MZB" in g["remarks"]
    import pytest
    with pytest.raises(ValueError):
        logbook.update_flight(f["id"], status="crashed")


def test_simbrief_plan_with_several_alternates():
    import copy, demo, simbrief
    raw = copy.deepcopy(demo.OFP)
    first = raw["alternate"]
    raw["alternate"] = [first, dict(first, icao_code="KVGT", name="North Las Vegas")]
    o = simbrief.summarize(raw)
    assert o["alternate"]["icao"] == first["icao_code"] and o["destination"]["icao"] == "KLAS"
    # odd shapes don't crash it either
    raw["general"] = [raw["general"]]
    raw["navlog"]["fix"] = raw["navlog"]["fix"] + ["junk"]
    assert simbrief.summarize(raw)["callsign"]
