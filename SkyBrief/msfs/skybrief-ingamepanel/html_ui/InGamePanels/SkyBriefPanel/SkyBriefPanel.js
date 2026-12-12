// SkyBrief toolbar panel: shows the SkyBrief app (running on this PC) inside MSFS.
var SKYBRIEF_URL = "http://localhost:5180/?mode=panel";

class SkyBriefPanelElement extends HTMLElement {
  connectedCallback() {
    this.frame = document.getElementById("SkyBriefFrame");
    this.offline = document.getElementById("SkyBriefOffline");
    this.online = false;
    this.check();
    var self = this;
    this.timer = setInterval(function () { self.check(); }, 5000);
  }
  disconnectedCallback() { clearInterval(this.timer); }
  check() {
    var self = this;
    var xhr = new XMLHttpRequest();
    xhr.open("GET", "http://localhost:5180/api/ping", true);
    xhr.timeout = 3000;
    xhr.onload = function () { self.setOnline(xhr.status === 200); };
    xhr.onerror = xhr.ontimeout = function () { self.setOnline(false); };
    xhr.send();
  }
  setOnline(ok) {
    if (ok === this.online) return;
    this.online = ok;
    this.offline.style.display = ok ? "none" : "flex";
    this.frame.style.display = ok ? "block" : "none";
    if (ok) this.frame.src = SKYBRIEF_URL + "&t=" + Date.now();
  }
}
window.customElements.define("skybrief-panel", SkyBriefPanelElement);
checkAutoload();
