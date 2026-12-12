import os

import logbook
import runways

CSV = '''"id","airport_ref","airport_ident","length_ft","width_ft","surface","lighted","closed","le_ident","le_latitude_deg","le_longitude_deg","le_elevation_ft","le_heading_degT","le_displaced_threshold_ft","he_ident","he_latitude_deg","he_longitude_deg","he_elevation_ft","he_heading_degT","he_displaced_threshold_ft"
1,1,"KLAS",9400,150,"ASP",1,0,"08R",36.0729,-115.1650,2100,90,,"26L",36.0729,-115.1330,2050,270,
'''


def test_grades():
    assert logbook.grade({"rate_fpm": -90, "tdz_ft": 1200, "centerline_ft": 3, "stable": True})[0] == "A+"
    assert logbook.grade({"rate_fpm": -650})[0] in ("D", "F")


def test_flight_recording(tmp_path, monkeypatch):
    path = tmp_path / "runways.csv"
    path.write_text(CSV)
    monkeypatch.setattr(runways, "PATH", str(path))
    runways._by_airport.clear()
    monkeypatch.setattr(logbook, "DIR", str(tmp_path / "logbook"))
    monkeypatch.setattr(logbook, "TRACK_EVERY", 0)
    monkeypatch.setattr(logbook, "nearest_airport", lambda lat, lon, max_nm=8: "KSAN" if lat < 34 else "KLAS")
    r = logbook.Recorder()
    r.ctx.update(callsign="N601GX", aircraft="Global Jet", stable=True)

    def s(**k):
        b = dict(lat=32.7336, lon=-117.1897, alt=17, on_ground=False, ias=0, gs=0, vs=0, hdg=270, fuel_lbs=9800)
        b.update(k)
        r.update(b)
    s(on_ground=True)
    s(on_ground=True, ias=130, gs=130)
    s(ias=145, vs=1500, alt=100)
    s(lat=34.5, lon=-116.3, alt=41000, vs=0)
    s(lat=36.07293, lon=-115.1381, alt=2060, vs=-140, ias=138)
    s(lat=36.07293, lon=-115.1381, alt=2050, on_ground=True, vs=-20, ias=135, gs=135)
    s(lat=36.0729, lon=-115.15, alt=2050, on_ground=True, ias=30, gs=30, fuel_lbs=5400)
    flights = logbook.list_flights()
    assert len(flights) == 1
    f = flights[0]
    assert (f["dep"], f["arr"]) == ("KSAN", "KLAS")
    land = f["landing"]
    assert land["rate_fpm"] == -140 and land["runway"] == "26L"
    assert 1400 < land["tdz_ft"] < 1600 and abs(land["centerline_ft"]) < 20
    assert land["grade"].startswith("A")
    assert os.path.exists(os.path.join(logbook.DIR, f["id"] + ".json"))
