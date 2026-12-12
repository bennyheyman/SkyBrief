"""Hoppie ACARS: PDC (predeparture clearance) by telex and basic CPDLC.

Hoppie asks clients to poll no more often than every 45-75 seconds, randomised,
so the poller below waits a random time in that window.
"""
import random
import re
import threading
import time
import requests

URL = "https://www.hoppie.nl/acars/system/connect.html"
_MSG_RE = re.compile(r"\{(\S+)\s+(\S+)\s+\{(.*?)\}\}", re.S)
_CPDLC_RE = re.compile(r"^/data2/(\d*)/(\d*)/([^/]*)/(.*)$", re.S)


class Hoppie:
    def __init__(self):
        self.logon = ""
        self.callsign = ""
        self.inbox = []          # newest last
        self._msg_num = 1
        self._lock = threading.Lock()
        self._poller = None
        self._stop = threading.Event()
        self.last_error = ""

    # --- low level -------------------------------------------------------
    def _send(self, to, type_, packet=""):
        if not self.logon:
            raise ValueError("Add your Hoppie logon code in Settings (get one free at hoppie.nl/acars).")
        if not self.callsign:
            raise ValueError("No callsign yet. Load your SimBrief plan or set a callsign in Settings.")
        r = requests.post(URL, data={
            "logon": self.logon, "from": self.callsign, "to": to.upper(),
            "type": type_, "packet": packet,
        }, timeout=20)
        text = r.text.strip()
        if not text.startswith("ok"):
            raise RuntimeError(f"Hoppie: {text}")
        return text

    def _next_num(self):
        with self._lock:
            n = self._msg_num
            self._msg_num += 1
            return n

    def _log(self, direction, station, type_, text, extra=None):
        item = {"time": time.strftime("%H:%M:%S"), "dir": direction, "station": station,
                "type": type_, "text": text}
        if extra:
            item.update(extra)
        with self._lock:
            self.inbox.append(item)
            self.inbox = self.inbox[-200:]
        return item

    # --- features --------------------------------------------------------
    def online_stations(self, stations):
        """Return which of these ATC callsigns are logged on to Hoppie."""
        text = self._send("SERVER", "ping", " ".join(s.upper() for s in stations))
        m = re.search(r"\{(.*)\}", text)
        return m.group(1).split() if m else []

    def request_pdc(self, station, actype, dep, dest, stand="", atis=""):
        msg = f"REQUEST PREDEP CLEARANCE {self.callsign} {actype} TO {dest} AT {dep}"
        if stand:
            msg += f" STAND {stand}"
        if atis:
            msg += f" ATIS {atis}"
        self._send(station, "telex", msg)
        return self._log("out", station.upper(), "telex", msg)

    def telex(self, to, text):
        self._send(to, "telex", text.upper())
        return self._log("out", to.upper(), "telex", text.upper())

    def cpdlc_logon(self, station):
        n = self._next_num()
        self._send(station, "cpdlc", f"/data2/{n}//Y/REQUEST LOGON")
        return self._log("out", station.upper(), "cpdlc", "REQUEST LOGON", {"num": n})

    def cpdlc_send(self, station, text, reply_to="", response="N"):
        """Send a CPDLC message. Use reply_to + WILCO/UNABLE/ROGER to answer an uplink."""
        n = self._next_num()
        self._send(station, "cpdlc", f"/data2/{n}/{reply_to}/{response}/{text.upper()}")
        return self._log("out", station.upper(), "cpdlc", text.upper(), {"num": n, "reply_to": reply_to})

    def poll_once(self):
        text = self._send(self.callsign, "poll")
        new = []
        for station, type_, packet in _MSG_RE.findall(text):
            extra = {}
            body = packet
            m = _CPDLC_RE.match(packet) if type_ == "cpdlc" else None
            if m:
                extra = {"num": m.group(1), "reply_to": m.group(2), "needs": m.group(3)}
                body = m.group(4).replace("@", " ").strip()
            new.append(self._log("in", station, type_, body, extra))
        return new

    # --- background poller -----------------------------------------------
    def start_polling(self, on_message=None):
        if self._poller and self._poller.is_alive():
            return
        self._stop.clear()

        def run():
            while not self._stop.is_set():
                try:
                    if self.logon and self.callsign:
                        for m in self.poll_once():
                            if on_message:
                                on_message(m)
                        self.last_error = ""
                except Exception as e:  # keep polling through network hiccups
                    self.last_error = str(e)
                self._stop.wait(random.uniform(45, 75))

        self._poller = threading.Thread(target=run, daemon=True)
        self._poller.start()

    def stop_polling(self):
        self._stop.set()
