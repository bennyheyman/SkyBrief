import callouts
import commands

PROF = callouts.profile_for("iniBuilds Global Jet")
DATA = {"flaps_positions": 5, "at_arm": False}


def p(text):
    return commands.parse(text, DATA, PROF)


def test_numbers():
    assert commands.normalize("heading two seven zero") == "heading 270"
    assert "10000" in commands.normalize("descend and maintain one zero thousand")
    assert "2500" in commands.normalize("twenty five hundred")
    assert "125.9" in commands.normalize("one two five point niner")


def test_gear_flaps():
    assert p("gear up").events == [("GEAR_UP", 0)]
    assert p("flaps six").events == [("FLAPS_SET", 8192)]
    assert p("flaps up").events == [("FLAPS_SET", 0)]
    assert not p("flaps forty").ok


def test_autopilot():
    assert p("heading two seven zero").events == [("HEADING_BUG_SET", 270)]
    assert p("climb flight level three five zero").events == [("AP_ALT_VAR_SET_ENGLISH", 35000)]
    assert p("descend and maintain one zero thousand").events == [("AP_ALT_VAR_SET_ENGLISH", 10000)]
    ev = p("vertical speed minus one thousand five hundred").events
    assert ev[0] == ("AP_VS_VAR_SET_ENGLISH", (-1500) & 0xFFFFFFFF) and ev[1][0] == "AP_VS_ON"
    assert p("autopilot on").events == [("AUTOPILOT_ON", 0)]
    assert p("autothrottle on").events == [("AUTO_THROTTLE_ARM", 0)]


def test_radios_and_squawk():
    assert p("tune com one standby one two five point niner").events == [("COM_STBY_RADIO_SET_HZ", 125900000)]
    assert p("com two active one two one decimal five").events == [("COM2_RADIO_SET_HZ", 121500000)]
    r = p("tune approach 125.9")
    assert not r.ok and r.ask  # asks which radio
    assert p("squawk four five two one").events == [("XPNDR_SET", 0x4521)]
    assert not p("squawk 9999").ok


def test_altimeter():
    assert p("altimeter two niner niner two").events == [("KOHLSMAN_SET", int(29.92 * 33.8639 * 16))]
    assert p("altimeter one zero one three").events == [("KOHLSMAN_SET", 1013 * 16)]
    assert p("altimeter standard").events == [("KOHLSMAN_SET", int(1013.25 * 16))]


def test_vspeeds_and_unknown():
    p("v one one three five v r one four zero v two one four five")
    assert callouts.pilot.ctx["vspeeds"] == {"v1": 135, "vr": 140, "v2": 145}
    assert not p("make me a sandwich").ok
