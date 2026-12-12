import checklists
import demo
import simbrief
import wx


def test_metar_decode():
    d = wx.decode("KONT 111553Z 00000KT 3SM BR BKN008 OVC015 13/12 A3004")
    assert d["category"] == "IFR"
    assert any("mist" in l for l in d["lines"]) and any("800 ft" in l for l in d["lines"])
    assert wx.decode("KSAN 111551Z 25008KT 10SM FEW015 SCT250 17/11 A3002")["category"] == "VFR"


def test_simbrief_summary():
    o = simbrief.summarize(demo.OFP)
    assert o["callsign"] == "N601GX" and o["origin"]["icao"] == "KSAN" and o["destination"]["icao"] == "KLAS"
    assert o["fuel"]["block"] == 9800 and o["sid"] == "PADRZ2" and o["star"] == "KEPEC3"
    assert o["route_points"][0]["ident"] == "KSAN"


def test_checklist_roundtrip_and_validation():
    text = checklists.to_text("inibuilds_global_jet")
    assert text.startswith("## Cockpit safety check | PREFLIGHT\nBattery - ON\nWindshield heat - ON\nAPU - START")
    lists = checklists.from_text(text)
    assert lists[0]["items"][0] == ["Battery", "ON"]
    try:
        checklists.from_text("## Test | BOGUS\nA - B")
        assert False
    except ValueError:
        pass
    assert checklists.find_for("", "GLEX")["id"] == "inibuilds_global_jet"


def test_log_redaction():
    import account
    log = ('POST logon=ABCD1234xyz&from=DAL123\nkey: sk-ant-api03-abcdefghijklmnop\n'
           '"password": "hunter22"\nAuthorization: Bearer 0123456789abcdef0123456789abcdef\nflaps 15 at 3000 ft')
    out = account.redact(log)
    for secret in ("ABCD1234xyz", "abcdefghijklmnop", "hunter22", "0123456789abcdef0123456789abcdef"):
        assert secret not in out
    assert "flaps 15 at 3000 ft" in out and "DAL123" in out


def test_setup_check_shape(monkeypatch):
    """The check never crashes, even with no internet and nothing set up, and every result says something useful."""
    import diagnostics
    import requests

    def offline(*a, **k):
        raise requests.ConnectionError("offline")
    monkeypatch.setattr(requests, "get", offline)
    monkeypatch.setattr(requests, "post", offline)
    monkeypatch.setattr(diagnostics.vatsim, "_cache", {"t": 0, "data": None})
    r = diagnostics.run({"simbrief_user": "", "ptt_button": None}, "")
    assert r["overall"] == "fail"
    names = {x["id"]: x for x in r["results"]}
    assert names["simbrief"]["status"] == "fail" and "Settings" in names["simbrief"]["fix"]
    assert names["vatsim"]["status"] == "fail"
    assert names["hoppie"]["status"] == "off"
    assert names["files"]["status"] == "ok"
    for x in r["results"]:
        assert x["status"] in ("ok", "warn", "fail", "off") and x["detail"]
        if x["status"] in ("warn", "fail"):
            assert x["fix"], x
