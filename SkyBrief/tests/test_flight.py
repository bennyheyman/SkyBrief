import callouts
import copilot
import demo
import simbrief
import voice
import wx


def test_full_flight_callouts(sent):
    voice.log.clear()
    ofp = simbrief.summarize(demo.OFP)
    for k in ("origin", "destination", "alternate"):
        ofp[k]["decoded"] = wx.decode(ofp[k]["metar"])
    cp = callouts.Copilot()
    cp.ctx.update(ofp=ofp, vspeeds={"v1": 125, "vr": 130}, clearance={"T": "4521"})
    cp.profile = callouts.profile_for("iniBuilds Global Jet")
    copilot.reset()
    b = dict(lat=32.7336, lon=-117.1897, alt=17, alt_agl=0, radio_alt=0, hdg=270, bank=0, ias=0, gs=0, vs=0, on_ground=True,
             overspeed=False, stall=False, flaps_index=2, flaps_positions=5, gear_down=True, spoilers=0, ap_alt=41000, ap_spd=0,
             has_loc=False, loc_dev=0, gs_dev=0, dh=200, da=0, fuel_lbs=9800, reverser=0, throttle=0, parking_brake=True,
             squawk=1200, taxi_lights=False, seatbelts=False)

    def step(**kw):
        b.update(kw)
        cp.update(dict(b))
    step()
    step(parking_brake=False, gs=10, throttle=20)
    for ias in (40, 70, 85, 120, 128, 135):
        step(ias=ias, gs=ias, throttle=95)
    step(on_ground=False, ias=145, vs=1500, alt=80, alt_agl=60, radio_alt=60)
    step(bank=40, alt=5000, alt_agl=5000, radio_alt=2500, vs=2500)
    step(bank=0)
    step(lat=36.0, lon=-115.0, alt=6000, alt_agl=3900, radio_alt=2600, vs=-900, ias=180, gear_down=True, flaps_index=4)
    for h in (2400, 990, 480, 305, 290, 205, 190, 55, 45, 35, 25, 15, 5):
        step(radio_alt=h, alt_agl=h, ias=150, vs=-700)
    step(on_ground=True, radio_alt=0, alt_agl=0, vs=0, ias=140, gs=140, spoilers=0.9, reverser=80, throttle=0)
    said = [l["text"] for l in voice.log]
    for expected in ("Squawk four five two one set", "Eighty knots", "V one", "Rotate", "Positive rate", "Bank angle, bank angle",
                     "Twenty five hundred", "One thousand", "Five hundred", "Hundred above", "Minimums", "Fifty", "Ten",
                     "Spoilers deployed", "Reversers normal"):
        assert expected in said, expected
    assert ("XPNDR_SET", 0x4521) in sent
    assert ("TAXI_LIGHTS_SET", 1) in sent


def test_takeoff_config_warning(sent):
    voice.log.clear()
    cp = callouts.Copilot()
    d = dict(lat=1, lon=1, alt=0, alt_agl=0, radio_alt=0, on_ground=True, gs=20, throttle=85, flaps_index=0, spoilers=0.5,
             parking_brake=True, ias=20, vs=0)
    cp.update(d)
    cp.update(d)
    said = [l["text"] for l in voice.log]
    assert "Config. Flaps" in said and "Config. Spoilers" in said and "Config. Parking brake" in said
