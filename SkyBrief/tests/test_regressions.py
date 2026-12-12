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
