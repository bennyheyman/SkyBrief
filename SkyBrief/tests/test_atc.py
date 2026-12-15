import json
import math
import random
import struct

import ai
import atc_listener as A


def test_callsign_matching():
    assert A.addressed_to_us("November six zero one golf x-ray, climb and maintain one zero thousand", "N601GX")
    assert A.addressed_to_us("one golf x-ray contact SoCal approach", "N601GX")
    assert not A.addressed_to_us("Southwest 1234 descend and maintain FL240", "N601GX")
    assert A.addressed_to_us("Southwest one two three four, descend", "SWA1234")
    assert not A.addressed_to_us("Delta 1234 turn left heading 270", "SWA1234")
    assert A.addressed_to_us("speedbird one two cleared to land", "BAW12")


def test_readback_check():
    items = {"altitude_ft": 10000, "heading": 270, "frequency": "124.350", "squawk": "4521", "runway": "26L"}
    good = A.check_readback(items, list(items), "one zero thousand, heading two seven zero, one two four point three five, squawk four five two one, runway two six left")
    assert all(good.values())
    bad = A.check_readback(items, list(items), "nine thousand, heading two seven zero, one two four point three five, squawk 4521, runway 26 right")
    assert not bad["altitude_ft"] and not bad["runway"] and bad["heading"]


def test_transmission_to_autofill(sent, monkeypatch):
    A.log.clear()
    A.pending.clear()
    monkeypatch.setitem(A.settings, "enabled", True)
    monkeypatch.setattr(ai, "ready", lambda: {"listener": True, "assistant": True, "voice": True, "speech": True, "any": True, "all": True})
    A.ctx.update(callsign="N601GX", telephony="", fixes=[])
    monkeypatch.setattr(ai, "transcribe", lambda w, s, p="": "November six zero one golf x-ray, descend and maintain one one thousand, contact approach one two five point niner")
    monkeypatch.setattr(ai, "chat", lambda *a, **k: json.dumps({"to_us": True, "items": {"altitude_ft": 11000, "frequency": "125.900"}, "readback": ["altitude_ft", "frequency"]}))
    A.handle_transmission(b"", 3)
    monkeypatch.setattr(ai, "transcribe", lambda w, s, p="": "down to one one thousand, one two five point nine, one golf x-ray")
    A.handle_readback(b"", 2)
    assert A.log[-1]["status"] == "readback correct"
    assert ("AP_ALT_VAR_SET_ENGLISH", 11000) in sent and ("COM_STBY_RADIO_SET_HZ", 125900000) in sent


def test_segmenter_finds_one_transmission():
    segs = []
    sg = A.Segmenter(lambda pcm, secs: segs.append(secs))

    def tone(sec, amp):
        return b"".join(struct.pack("<h", int(amp * (math.sin(2 * math.pi * (200 + 80 * math.sin(i / 300)) * i / 16000)
                                                     + 0.3 * random.uniform(-1, 1)))) for i in range(int(16000 * sec)))
    sg.feed(tone(0.5, 0)); sg.feed(tone(1.2, 8000)); sg.feed(tone(1.0, 0))
    assert len(segs) == 1 and 1.2 <= segs[0] <= 2.5
