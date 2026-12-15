"""Copilot callouts, Safety Watch and routine actions, driven by each sim sample.

Everything here is switchable in settings (see DEFAULTS). Callouts and warnings
are spoken through voice.say(); routine actions are sent through sim.send().
"""
import json
import os
import re
import time

import copilot
import voice
from samples import steady

HERE = os.path.dirname(os.path.abspath(__file__))

DEFAULTS = {
    # callouts
    "takeoff_80": True, "v1_rotate": True, "positive_rate": True,
    "thousand_to_go": True, "transition": True, "ten_thousand": True,
    "alt_2500": True, "alt_1000": True, "alt_500": True, "hundred_above": True, "minimums": True,
    "countdown": True, "spoilers": True, "reversers": True,
    "dev_speed": True, "dev_loc_gs": True,
    # safety watch
    "safety_bank": True, "safety_speed": True, "safety_flap_gear": True, "safety_config": True,
    "safety_unstable": True, "safety_fuel": True,
    # routine actions
    "routine_lights": True, "routine_signs": True, "routine_xpdr": True, "routine_altimeter": True,
    "routine_gear": True,
}
LBS_PER_KG = 2.20462


def load_profiles():
    import paths
    with open(paths.res("aircraft", "profiles.json"), encoding="utf-8") as f:
        return json.load(f)


def profile_for(title):
    profiles = load_profiles()
    t = (title or "").lower()
    for key, p in profiles.items():
        if key.startswith("_") or key == "default":
            continue
        if any(m in t for m in p.get("match", [])):
            return {**profiles["default"], **p, "id": key}
    return {**profiles["default"], "id": "default"}


def _num_words(n):
    """Speak numbers the way pilots do: 4521 -> 'four five two one'."""
    words = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "niner"]
    return " ".join(words[int(c)] for c in str(n) if c.isdigit())


class Copilot:
    def __init__(self):
        self.cfg = dict(DEFAULTS)
        self.ctx = {"ofp": None, "clearance": None, "vspeeds": {}, "min_override": None,
                    "aircraft": "", "transition_alt": 18000}
        self.p = None              # previous sample
        self.done = set()          # one-shot callouts this flight
        self.last = {}             # rate limiting: key -> time
        self.touchdown_t = None
        self.profile = profile_for("")

    # --- helpers -----------------------------------------------------------
    def on(self, key):
        return self.cfg.get(key, True)

    def once(self, key, text, kind="callout", priority=False):
        if key in self.done:
            return False
        self.done.add(key)
        voice.say(text, kind, priority)
        return True

    def every(self, key, seconds, text, kind="warning", priority=True):
        now = time.time()
        if now - self.last.get(key, 0) >= seconds:
            self.last[key] = now
            voice.say(text, kind, priority)

    @staticmethod
    def up(p, d, key, thr):
        a, b = p.get(key), d.get(key)
        return a is not None and b is not None and a < thr <= b

    @staticmethod
    def down(p, d, key, thr):
        a, b = p.get(key), d.get(key)
        return a is not None and b is not None and a > thr >= b

    def reset_flight(self):
        import checklists
        checklists.reset_ticks()
        self.done.clear()
        self.last.clear()
        self.touchdown_t = None

    # --- main entry -----------------------------------------------------------
    def update(self, d):
        d = steady(d, self.p)
        if not d or d.get("lat") is None:
            return
        p = self.p or d
        self.p = d
        ofp = self.ctx["ofp"]
        phase = copilot.update(d, ofp)
        ra = d.get("radio_alt") if d.get("radio_alt") not in (None, 0) else d.get("alt_agl")
        d = dict(d, ra=ra)
        p = dict(p, ra=p.get("radio_alt") if p.get("radio_alt") not in (None, 0) else p.get("alt_agl"))

        # new flight: parked with the parking brake set for a minute after landing
        if phase == "TAXI_IN" and d.get("parking_brake") and (d.get("gs") or 0) < 1:
            self.last.setdefault("parked", time.time())
            if time.time() - self.last["parked"] > 60:
                copilot.reset()
                self.reset_flight()
                return
        else:
            self.last.pop("parked", None)

        self._takeoff(p, d, phase)
        self._climb_descent(p, d, phase)
        self._approach(p, d, phase)
        self._rollout(p, d)
        self._safety(p, d, phase, ofp)
        self._routine(p, d, phase, ofp)

    # --- callouts --------------------------------------------------------------
    def _takeoff(self, p, d, phase):
        if d["on_ground"] and (d.get("ias") or 0) > 40:
            self.done.add("roll")          # a real takeoff roll happened this flight
        # Takeoff roll: on the ground and speeding up through the number. (It used to also need the throttle
        # reading above 50%, which single-lever jets like the Vision Jet with autothrottle may never report.)
        if d["on_ground"]:
            if self.on("takeoff_80") and self.up(p, d, "ias", 80):
                self.once("80", "Eighty knots")
            v = self.ctx["vspeeds"]
            v1, vr = v.get("v1"), v.get("vr")
            if self.on("v1_rotate") and v1 and self.up(p, d, "ias", v1):
                self.once("v1", "V one, rotate" if vr and abs(vr - v1) < 2 else "V one")
            if self.on("v1_rotate") and vr and v1 and abs(vr - v1) >= 2 and self.up(p, d, "ias", vr):
                self.once("vr", "Rotate")
        # Positive rate: after a real takeoff roll, climbing, between 20 and 2,000 ft. It no longer depends on
        # the flight phase, so it still fires if the phase got confused.
        if (not d["on_ground"] and (d.get("vs") or 0) > 300 and 20 < (d.get("ra") or 0) < 2000
                and ("roll" in self.done or "80" in self.done) and "posrate" not in self.done):
            self.done.add("posrate")
            gear_up = self.on("routine_gear") and d.get("gear_retractable") and d.get("gear_down")
            if gear_up:
                import sim
                sim.send("GEAR_UP")
                self.last["gear_cmd"] = time.time()
            if self.on("positive_rate") or gear_up:
                voice.say("Positive rate" + (", gear up" if gear_up else ""), "callout", True)
        # Then confirm the gear really came up (or say it didn't).
        if "gear_cmd" in self.last and "gearconf" not in self.done:
            if not d.get("gear_down"):
                self.once("gearconf", "Gear is up")
            elif time.time() - self.last["gear_cmd"] > 5:
                self.once("gearconf", "Gear still down. Check the gear lever", "warning", True)

    def _climb_descent(self, p, d, phase):
        if d["on_ground"]:
            return
        tgt = d.get("ap_alt")
        if self.on("thousand_to_go") and tgt and abs(d.get("vs") or 0) > 300:
            before, now = abs(tgt - (p.get("alt") or 0)), abs(tgt - d["alt"])
            if before > 1000 >= now and now > 200:
                self.every("1000togo", 20, "One thousand to go", kind="callout", priority=False)
        ta = self.ctx["transition_alt"]
        if self.on("transition"):
            if self.up(p, d, "alt", ta):
                self.every("ta", 60, "Transition altitude, altimeter standard", "callout", False)
            if self.down(p, d, "alt", ta):
                self.every("tl", 60, "Transition level, altimeter set", "callout", False)
        if self.on("ten_thousand"):
            if self.up(p, d, "alt", 10000):
                self.every("10k_up", 60, "Ten thousand", "callout", False)
            if self.down(p, d, "alt", 10000):
                self.every("10k_dn", 60, "Ten thousand. Speed two fifty, lights on", "callout", False)

    def _minimums(self, d):
        if self.ctx["min_override"]:
            return ("ra", self.ctx["min_override"])
        if d.get("dh") and d["dh"] > 0:
            return ("ra", d["dh"])
        if d.get("da") and d["da"] > 0:
            return ("alt", d["da"])
        return (None, None)

    def _approach(self, p, d, phase):
        if d["on_ground"] or phase not in ("DESCENT", "APPROACH") or (d.get("vs") or 0) > 0:
            return
        for thr, key, text in ((2500, "alt_2500", "Twenty five hundred"), (1000, "alt_1000", "One thousand"),
                               (500, "alt_500", "Five hundred")):
            if self.on(key) and self.down(p, d, "ra", thr):
                self.once(f"ra{thr}", text)
                if thr == self._stable_gate():
                    self._stable_check(d)
        ref, mins = self._minimums(d)
        if ref and mins:
            if self.on("hundred_above") and self.down(p, d, ref, mins + 100):
                self.once("100above", "Hundred above")
            if self.on("minimums") and self.down(p, d, ref, mins):
                self.once("mins", "Minimums")
        if self.on("countdown"):
            for h in (50, 40, 30, 20, 10):
                if self.down(p, d, "ra", h):
                    self.once(f"c{h}", {50: "Fifty", 40: "Forty", 30: "Thirty", 20: "Twenty", 10: "Ten"}[h])
        if (d.get("ra") or 9999) < 1000 and phase == "APPROACH":
            if self.on("dev_speed") and d.get("ap_spd") and abs(d["ias"] - d["ap_spd"]) > 10:
                self.every("devspd", 8, "Speed", "callout", False)
            if self.on("dev_loc_gs") and d.get("has_loc"):
                if abs(d.get("loc_dev") or 0) > 63:
                    self.every("devloc", 8, "Localizer", "callout", False)
                if abs(d.get("gs_dev") or 0) > 59:
                    self.every("devgs", 8, "Glideslope", "callout", False)

    def _rollout(self, p, d):
        if p.get("on_ground") is False and d["on_ground"] and "posrate" in self.done:
            self.touchdown_t = time.time()
        if not self.touchdown_t or time.time() - self.touchdown_t > 60:
            return
        if self.on("spoilers") and (d.get("spoilers") or 0) > 0.5:
            self.once("spoilers", "Spoilers deployed")
        if self.on("reversers") and (d.get("reverser") or 0) > 50:
            self.once("reversers", "Reversers normal")

    # --- safety watch ----------------------------------------------------------
    def _stable_gate(self):
        ofp = self.ctx["ofp"]
        cat = ((ofp or {}).get("destination", {}).get("decoded") or {}).get("category", "VFR")
        return 1000 if cat in ("IFR", "LIFR", "MVFR") else 500

    def _stable_check(self, d):
        if not self.on("safety_unstable"):
            return
        problems = []
        if not d.get("gear_down"):
            problems.append("gear")
        lf = self.profile.get("landing_flaps_index")
        if lf is not None and d.get("flaps_positions") == len(self.profile.get("flaps") or []):
            if (d.get("flaps_index") or 0) < lf:
                problems.append("flaps")
        elif (d.get("flaps_index") or 0) == 0:
            problems.append("flaps")
        if (d.get("vs") or 0) < -1000:
            problems.append("sink rate")
        if d.get("ap_spd") and d["ias"] > d["ap_spd"] + 20:
            problems.append("speed")
        import logbook
        logbook.recorder.ctx["stable"] = not problems
        if problems:
            voice.say("Unstable: " + ", ".join(problems) + ". Go around?", "warning", True)
        else:
            voice.say("Stable", "callout")

    def _safety(self, p, d, phase, ofp):
        prof = self.profile
        air = not d["on_ground"]
        if self.on("safety_bank") and air and abs(d.get("bank") or 0) > (prof.get("bank_limit") or 35):
            self.every("bank", 5, "Bank angle, bank angle")
        if self.on("safety_speed") and air:
            if d.get("overspeed"):
                self.every("ovsp", 5, "Overspeed")
            if d.get("stall") and (d.get("ra") or 0) > 50:
                self.every("stall", 5, "Low speed, low speed")
        if self.on("safety_flap_gear") and air:
            flaps = prof.get("flaps")
            fi = d.get("flaps_index") or 0
            if flaps and d.get("flaps_positions") == len(flaps) and fi < len(flaps):
                lim = flaps[fi][1]
                if lim and d["ias"] > lim + 3:
                    self.every("flapsp", 6, "Flap overspeed")
            if prof.get("gear_limit") and d.get("gear_down") and d["ias"] > prof["gear_limit"] + 3:
                self.every("gearsp", 6, "Gear speed")
        if self.on("safety_config"):
            if d["on_ground"] and (d.get("throttle") or 0) > 70 and (d.get("gs") or 0) > 15:
                if (d.get("flaps_index") or 0) == 0:
                    self.every("cfgflap", 5, "Config. Flaps")
                if (d.get("spoilers") or 0) > 0.1:
                    self.every("cfgspl", 5, "Config. Spoilers")
                if d.get("parking_brake"):
                    self.every("cfgpb", 5, "Config. Parking brake")
            if air and phase == "APPROACH" and (d.get("ra") or 9999) < 800 and not d.get("gear_down") \
                    and (d.get("vs") or 0) < 0:
                self.every("cfggear", 5, "Too low, gear")
        if self.on("safety_fuel") and air and ofp and phase in ("CLIMB", "CRUISE", "DESCENT"):
            self._fuel(d, ofp)

    def _fuel(self, d, ofp):
        now = time.time()
        if now - self.last.get("fuelcheck", 0) < 60 or d.get("fuel_lbs") is None:
            return
        self.last["fuelcheck"] = now
        k = LBS_PER_KG if ofp.get("units", "lbs").lower().startswith("kg") else 1.0
        f = {key: (v or 0) * k for key, v in ofp["fuel"].items()}
        o, dst = ofp["origin"], ofp["destination"]
        total = copilot._nm(o["lat"], o["lon"], dst["lat"], dst["lon"]) or 1
        left = copilot._nm(d["lat"], d["lon"], dst["lat"], dst["lon"])
        frac = max(0.0, min(1.0, 1 - left / total))
        expected = f["block"] - f["taxi"] - f["trip"] * frac
        landing = d["fuel_lbs"] - f["trip"] * (1 - frac)
        if landing < f["reserve"]:
            self.every("fuelres", 600, "Fuel. We'll land below reserve")
        elif d["fuel_lbs"] < expected - 500:
            self.every("fuelplan", 600, f"Fuel. About {int((expected - d['fuel_lbs']) / 100) * 100} pounds behind the plan")

    # --- routine actions ---------------------------------------------------------
    def _routine(self, p, d, phase, ofp):
        import sim
        if self.on("routine_xpdr"):
            sq = (self.ctx.get("clearance") or {}).get("T")
            if sq and phase in ("PREFLIGHT", "TAXI_OUT") and f"sq{sq}" not in self.done:
                cur = d.get("squawk")
                if str(cur or "").zfill(4) != sq:
                    sim.send("XPNDR_SET", int(sq, 16))  # BCD16: 4521 -> 0x4521
                    self.once(f"sq{sq}", f"Squawk {_num_words(sq)} set")
        if self.on("routine_lights"):
            if phase == "TAXI_OUT" and not d.get("taxi_lights") and "lt_taxi" not in self.done:
                sim.send("TAXI_LIGHTS_SET", 1); self.done.add("lt_taxi")
            if phase == "TAKEOFF" and "lt_to" not in self.done:
                sim.send("LANDING_LIGHTS_SET", 1); sim.send("STROBES_SET", 1); self.done.add("lt_to")
            if self.up(p, d, "alt", 10000) and not d["on_ground"]:
                sim.send("LANDING_LIGHTS_SET", 0)
            if self.down(p, d, "alt", 10000) and not d["on_ground"]:
                sim.send("LANDING_LIGHTS_SET", 1)
            if phase == "TAXI_IN" and "lt_in" not in self.done:
                sim.send("LANDING_LIGHTS_SET", 0); sim.send("STROBES_SET", 0); self.done.add("lt_in")
        if self.on("routine_signs"):
            if phase == "TAXI_OUT" and not d.get("seatbelts") and "sb_on" not in self.done:
                sim.send("CABIN_SEATBELTS_ALERT_SWITCH_TOGGLE"); self.done.add("sb_on")
            if phase == "TAXI_IN" and d.get("seatbelts") and "sb_off" not in self.done and d.get("gs", 0) < 1:
                sim.send("CABIN_SEATBELTS_ALERT_SWITCH_TOGGLE"); self.done.add("sb_off")
        if self.on("routine_altimeter") and not d["on_ground"]:
            ta = self.ctx["transition_alt"]
            if self.up(p, d, "alt", ta):
                sim.send("KOHLSMAN_SET", int(1013.25 * 16))
            if self.down(p, d, "alt", ta):
                qnh = qnh_hpa((ofp or {}).get("destination", {}).get("metar", ""))
                if qnh:
                    sim.send("KOHLSMAN_SET", int(qnh * 16))
                else:
                    sim.send("BAROMETRIC")  # the sim's local pressure


def qnh_hpa(metar):
    m = re.search(r"\bA(\d{4})\b", metar or "")
    if m:
        return int(m.group(1)) / 100 * 33.8639
    m = re.search(r"\bQ(\d{4})\b", metar or "")
    return float(m.group(1)) if m else None


pilot = Copilot()
