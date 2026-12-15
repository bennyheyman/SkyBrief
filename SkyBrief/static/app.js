"use strict";
var __async = (__this, __arguments, generator) => {
  return new Promise((resolve, reject) => {
    var fulfilled = (value) => {
      try {
        step(generator.next(value));
      } catch (e) {
        reject(e);
      }
    };
    var rejected = (value) => {
      try {
        step(generator.throw(value));
      } catch (e) {
        reject(e);
      }
    };
    var step = (x) => x.done ? resolve(x.value) : Promise.resolve(x.value).then(fulfilled, rejected);
    step((generator = generator.apply(__this, __arguments)).next());
  });
};
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s != null ? s : "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const fmt = (n) => n || n === 0 ? Number(n).toLocaleString("en-US") : "-";
const S = { ofp: null, vatsim: null, settings: {}, sim: null, inboxCount: -1, mapReady: false };
function api(path, body) {
  return __async(this, null, function* () {
    const opt = body ? { method: "POST", headers: { "Content-Type": "application/json", "X-SkyBrief": "1" }, body: JSON.stringify(body) } : {};
    const r = yield fetch(path, opt);
    const j = yield r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || `HTTP ${r.status}`);
    return j;
  });
}
function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.style.display = "block";
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.style.display = "none", 6e3);
}
document.querySelectorAll("#tabs button").forEach((b) => b.addEventListener("click", () => showTab(b.dataset.v)));
function showTab(v) {
  var _a;
  document.querySelectorAll("#tabs button").forEach((x) => x.classList.toggle("active", x.dataset.v === v));
  document.querySelectorAll(".view").forEach((x) => x.classList.toggle("active", x.id === "view-" + v));
  if (v === "acars") (_a = $("#tab-acars").querySelector(".dot")) == null ? void 0 : _a.remove();
  if (v === "map") initMap();
  if (v === "logbook") loadLogbook();
  if (v === "checklist") loadChecklist();
  if (!document.body.classList.contains("insim")) history.replaceState(null, "", "#" + v);
}
const PHON = {
  A: "Alpha",
  B: "Bravo",
  C: "Charlie",
  D: "Delta",
  E: "Echo",
  F: "Foxtrot",
  G: "Golf",
  H: "Hotel",
  I: "India",
  J: "Juliett",
  K: "Kilo",
  L: "Lima",
  M: "Mike",
  N: "November",
  O: "Oscar",
  P: "Papa",
  Q: "Quebec",
  R: "Romeo",
  S: "Sierra",
  T: "Tango",
  U: "Uniform",
  V: "Victor",
  W: "Whiskey",
  X: "X-ray",
  Y: "Yankee",
  Z: "Zulu"
};
const DIG = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "niner"];
const spell = (s) => [...String(s).toUpperCase()].map((c) => PHON[c] || (/\d/.test(c) ? DIG[+c] : c)).join(" ");
function loadSettings() {
  return __async(this, null, function* () {
    var _a;
    S.settings = yield api("/api/settings");
    const s = S.settings;
    $("#s-sb-user").value = s.simbrief_user || "";
    $("#s-sb-id").value = s.simbrief_id || "";
    $("#s-hoppie").placeholder = s.hoppie_logon ? "Saved (type to change)" : "From hoppie.nl/acars";
    $("#s-cs").value = s.callsign || "";
    $("#s-cid").value = s.vatsim_cid || "";
    $("#s-chime").checked = !!s.chime;
    $("#s-read").checked = !!s.read_aloud;
    $("#s-speakbrief").checked = !!s.speak_briefing;
    $("#s-radius").value = s.traffic_radius_nm || 150;
    $("#s-ts-d").value = s.text_scale_desktop || 100;
    $("#s-ts-d-v").textContent = $("#s-ts-d").value;
    $("#s-ts-i").value = s.text_scale_insim || 100;
    $("#s-ts-i-v").textContent = $("#s-ts-i").value;
    applyTextScale();
    $("#s-units").value = s.units || "auto";
    $("#s-ta").value = s.transition_alt || 18e3;
    $("#s-voiceon").checked = s.voice_on !== false;
    $("#s-vol").value = (_a = s.volume) != null ? _a : 80;
    $("#s-vol-v").textContent = $("#s-vol").value;
    S.voiceWanted = s.voice || "";
    $("#btn-speak").style.display = s.speak_briefing ? "" : "none";
    $("#p-demo").style.display = s.demo ? "" : "none";
  });
}
$("#btn-save").onclick = () => __async(this, null, function* () {
  yield api("/api/settings", {
    simbrief_user: $("#s-sb-user").value.trim(),
    simbrief_id: $("#s-sb-id").value.trim(),
    hoppie_logon: $("#s-hoppie").value.trim(),
    callsign: $("#s-cs").value.trim().toUpperCase(),
    vatsim_cid: $("#s-cid").value.replace(/\D/g, ""),
    chime: $("#s-chime").checked,
    read_aloud: $("#s-read").checked,
    speak_briefing: $("#s-speakbrief").checked,
    traffic_radius_nm: +$("#s-radius").value || 150,
    text_scale_desktop: +$("#s-ts-d").value,
    text_scale_insim: +$("#s-ts-i").value,
    units: $("#s-units").value,
    transition_alt: +$("#s-ta").value || 18e3,
    voice_on: $("#s-voiceon").checked,
    volume: +$("#s-vol").value,
    voice: $("#s-voice").value
  });
  $("#s-hoppie").value = "";
  $("#save-msg").textContent = "Saved";
  setTimeout(() => $("#save-msg").textContent = "", 2e3);
  yield loadSettings();
  loadOFP(true);
});
function applyTextScale(preview) {
  const insim = document.body.classList.contains("insim");
  const v = preview || (insim ? S.settings.text_scale_insim : S.settings.text_scale_desktop) || 100;
  document.body.style.zoom = v / 100;
  if (M.map) setTimeout(() => M.map.invalidateSize(), 50);
}
[["#s-ts-d", "#s-ts-d-v", false], ["#s-ts-i", "#s-ts-i-v", true]].forEach(([inp, out, forInsim]) => $(inp).addEventListener("input", (e) => {
  $(out).textContent = e.target.value;
  if (forInsim === document.body.classList.contains("insim")) applyTextScale(+e.target.value);
}));
$("#s-vol").addEventListener("input", (e) => $("#s-vol-v").textContent = e.target.value);
const TOGGLES = [
  ["Takeoff", [["takeoff_80", "80 knots"], ["v1_rotate", "V1 / rotate"], ["positive_rate", "Positive rate"]]],
  ["Climb and descent", [["thousand_to_go", "1000 to go"], ["transition", "Transition altitude/level"], ["ten_thousand", "10,000 ft check"]]],
  ["Approach", [["alt_2500", "2500"], ["alt_1000", "1000"], ["alt_500", "500"], ["hundred_above", "100 above"], ["minimums", "Minimums"], ["countdown", "50-40-30-20-10"]]],
  ["Rollout and deviations", [["spoilers", "Spoilers deployed"], ["reversers", "Reversers normal"], ["dev_speed", "Speed deviation"], ["dev_loc_gs", "Localizer/glideslope"]]],
  ["Safety Watch", [["safety_bank", "Bank angle"], ["safety_speed", "Overspeed / low speed"], ["safety_flap_gear", "Flap and gear speeds"], ["safety_config", "Takeoff and landing config"], ["safety_unstable", "Unstable approach"], ["safety_fuel", "Fuel vs plan"]]],
  ["Routine (copilot does these)", [["routine_lights", "Lights"], ["routine_signs", "Seatbelt signs"], ["routine_xpdr", "Squawk from clearance"], ["routine_altimeter", "Altimeter at transition"], ["routine_gear", "Gear up at positive rate"]]]
];
function loadCopilotOptions() {
  return __async(this, null, function* () {
    var _a;
    try {
      const o = yield api("/api/copilot/options");
      $("#toggles").innerHTML = TOGGLES.map(([g, items]) => `<div class="grp"><b>${esc(g)}</b>` + items.map(([k, label]) => `<label><input type="checkbox" data-k="${k}" ${o.callouts[k] !== false ? "checked" : ""}>${esc(label)}</label>`).join("") + "</div>").join("");
      $("#s-voice").innerHTML = `<option value="">Windows default</option>` + (o.voices || []).map((v) => `<option value="${esc(v.id)}">${esc(v.name)}</option>`).join("");
      $("#s-voice").value = S.voiceWanted || "";
      $("#ptt-mic").innerHTML = `<option value="">Windows default mic</option>` + (o.mics || []).map((m) => `<option value="${m.id}">${esc(m.name)}</option>`).join("");
      $("#ptt-mic").value = (_a = S.settings.ptt_mic) != null ? _a : "";
      if (o.voice && o.voice.ok === false) $("#ptt-hint").textContent = o.voice.error;
    } catch (e) {
    }
  });
}
$("#btn-save-toggles").onclick = () => __async(this, null, function* () {
  const c = {};
  document.querySelectorAll("#toggles input[data-k]").forEach((i) => c[i.dataset.k] = i.checked);
  yield api("/api/settings", { callouts: c });
  $("#toggles-msg").textContent = "Saved";
  setTimeout(() => $("#toggles-msg").textContent = "", 2e3);
});
$("#ptt-mic").onchange = (e) => api("/api/settings", { ptt_mic: e.target.value === "" ? null : +e.target.value });
function sendCommand(text) {
  return __async(this, null, function* () {
    if (!text.trim()) return;
    try {
      const r = yield api("/api/copilot/command", { text });
      $("#cmd-out").textContent = (r.ok ? "Copilot: " : "Copilot: ") + r.readback + (r.ok && !r.sim_connected && r.events.length ? " (sim not connected)" : "");
      pollCopilot();
    } catch (e) {
      toast(e.message);
    }
  });
}
$("#btn-cmd").onclick = () => {
  sendCommand($("#cmd").value);
  $("#cmd").value = "";
};
$("#cmd").addEventListener("keydown", (e) => {
  if (e.key === "Enter") $("#btn-cmd").click();
});
[["#v-v1", "v1"], ["#v-vr", "vr"], ["#v-v2", "v2"]].forEach(([id, k]) => $(id).addEventListener("change", (e) => e.target.value && sendCommand(`${k} ${e.target.value}`)));
$("#v-min").addEventListener("change", (e) => e.target.value && sendCommand(`minimums ${e.target.value}`));
$("#btn-testvoice").onclick = () => api("/api/copilot/test-voice", {}).then(pollCopilot);
$("#btn-bind").onclick = () => __async(this, null, function* () {
  yield api("/api/ptt/bind", {});
  $("#ptt-btn").textContent = "Press the button now\u2026";
  const t = setInterval(() => __async(this, null, function* () {
    const p = yield api("/api/ptt");
    if (!p.binding) {
      clearInterval(t);
      renderPtt(p);
    }
  }), 500);
});
function renderPtt(p) {
  if (!p) return;
  $("#ptt-btn").textContent = p.button != null ? `${p.device || "Joystick"}, button ${p.button + 1}` : "Not set";
  $("#ptt-state").textContent = p.error ? p.error : { off: "Off", ready: "Ready", listening: "Listening\u2026", thinking: "Working it out\u2026" }[p.state] || p.state;
  $("#ptt-heard").textContent = p.last_heard || "-";
}
function pollCopilot() {
  return __async(this, null, function* () {
    try {
      const c = yield api("/api/copilot");
      $("#phase-strip").innerHTML = c.phases.map((p, i) => `<span class="${i < c.index ? "done" : i === c.index ? "now" : ""}">${esc(p)}</span>`).join("");
      $("#next-title").textContent = c.next.title;
      $("#next-detail").textContent = c.next.detail;
      renderPtt(c.ptt);
      const log = (c.log || []).slice().reverse();
      $("#cp-log").innerHTML = log.length ? log.map((l) => `<div class="${esc(l.kind)}"><span class="t">${esc(l.time)}</span>${esc(l.text)}</div>`).join("") : `<div class="empty">Nothing yet.</div>`;
      const v = c.vspeeds || {};
      [["#v-v1", "v1"], ["#v-vr", "vr"], ["#v-v2", "v2"]].forEach(([id, k]) => {
        if (v[k] && document.activeElement !== $(id)) $(id).value = v[k];
      });
      if (c.minimums && document.activeElement !== $("#v-min")) $("#v-min").value = c.minimums;
    } catch (e) {
    }
  });
}
function loadOFP(refresh) {
  return __async(this, null, function* () {
    var _a;
    $("#brief-status").textContent = refresh ? "Fetching your latest SimBrief plan\u2026" : "Loading\u2026";
    try {
      S.ofp = yield api("/api/ofp" + (refresh ? "?refresh=1" : ""));
      $("#brief-status").textContent = `Plan for ${S.ofp.callsign} loaded`;
      renderBrief();
      renderBar();
      (_a = $("#pdc-station")).value || (_a.value = S.ofp.origin.icao);
      loadVatsim();
      if (S.mapReady) drawRoute();
    } catch (e) {
      $("#brief-status").textContent = e.message;
      $("#brief").innerHTML = `<div class="card"><h3>No plan yet</h3>Add your SimBrief username in Settings, generate a flight on simbrief.com, then press Refresh plan.</div>`;
    }
  });
}
$("#btn-refresh").onclick = () => loadOFP(true);
$("#btn-speak").onclick = () => {
  var _a;
  return speak(((_a = S.ofp) == null ? void 0 : _a.briefing_text) || "");
};
const stat = (k, v) => `<div class="stat"><span>${esc(k)}</span><span>${v}</span></div>`;
function wxCard(title, a) {
  if (!a || !a.icao) return "";
  const d = a.decoded || {};
  return `<div class="card"><h3>${esc(title)} weather \xB7 ${esc(a.icao)}${d.category ? `<span class="cat ${esc(d.category)}">${esc(d.category)}</span>` : ""}</h3>
    <div class="raw">${esc(a.metar || "No METAR")}</div>
    <p class="plain"><b>${esc(d.summary || "")}</b></p>
    ${(d.lines || []).map((l) => `<div class="hint" style="color:var(--text)">\u2022 ${esc(l)}</div>`).join("")}</div>`;
}
function renderBrief() {
  const o = S.ofp, f = o.fuel, w = o.weights, u = esc(o.units);
  const isa = o.isa_dev;
  const isaTxt = isa === 0 ? "Standard temperature" : `${Math.abs(isa)}\xB0C ${isa > 0 ? "warmer" : "colder"} than standard${isa > 0 ? ", so climb performance is a bit lower" : ", so the engines perform a bit better"}`;
  const wc = o.avg_wind.comp;
  const windTxt = wc === 0 ? "No real head- or tailwind" : `${Math.abs(wc)} kt ${wc > 0 ? "tailwind (speeds you up)" : "headwind (slows you down)"}`;
  $("#brief").innerHTML = `
  <div class="grid">
    <div class="card"><h3>Flight</h3>
      <div class="big">${esc(o.origin.icao)} <span style="color:var(--magenta)">\u2192</span> ${esc(o.destination.icao)}</div>
      <div class="hint">${esc(o.origin.name)} to ${esc(o.destination.name)}</div>
      ${stat("Aircraft", `${esc(o.aircraft.name || o.aircraft.type)} \xB7 ${esc(o.aircraft.reg)}`)}
      ${stat("Cruise altitude", esc(o.cruise_fl))}
      ${stat("Distance / time", `${fmt(o.distance_nm)} nm \xB7 ${esc(o.ete)}`)}
      ${stat("Alternate", `${esc(o.alternate.icao || "None")}${o.alt_cruise ? ` at ${fmt(o.alt_cruise)} ft` : ""}`)}
    </div>
    <div class="card"><h3>Route</h3>
      <div class="route">${esc(o.route)}</div>
      ${stat("Departure runway", esc(o.origin.runway || "TBA"))}
      ${stat("SID (departure route)", esc(o.sid || "None"))}
      ${stat("STAR (arrival route)", esc(o.star || "None"))}
      ${stat("Arrival runway", esc(o.destination.runway || "TBA"))}
    </div>
    <div class="card"><h3>Fuel (${u})</h3>
      ${stat("Block (load this much)", `<b style="color:var(--green)">${fmt(f.block)}</b>`)}
      ${stat("Taxi", fmt(f.taxi))}
      ${stat("Trip burn", fmt(f.trip))}
      ${stat("Contingency + extra", fmt(f.contingency + f.extra))}
      ${stat("To alternate", fmt(f.alternate))}
      ${stat("Final reserve", fmt(f.reserve))}
      ${stat("Expected at landing", fmt(f.landing))}
      <div class="hint">You should land with about ${fmt(f.landing)} ${u}. That covers the alternate (${fmt(f.alternate)}) plus the reserve (${fmt(f.reserve)}).</div>
    </div>
    <div class="card"><h3>Weights (${u})</h3>
      ${stat("Passengers", fmt(w.pax))}
      ${stat("Payload", fmt(w.payload))}
      ${stat("Zero fuel weight", fmt(w.zfw))}
      ${stat("Takeoff weight", fmt(w.tow))}
      ${stat("Landing weight", fmt(w.ldw))}
    </div>
    <div class="card"><h3>Conditions en route</h3>
      ${stat("ISA deviation", `${isa > 0 ? "+" : ""}${isa}\xB0C`)}
      <div class="hint">${esc(isaTxt)}.</div>
      ${stat("Average wind", `${String(o.avg_wind.dir).padStart(3, "0")}\xB0 / ${o.avg_wind.spd} kt`)}
      <div class="hint">${esc(windTxt)}.</div>
    </div>
  </div>
  <div class="grid" style="margin-top:12px">
    ${wxCard("Departure", o.origin)}${wxCard("Arrival", o.destination)}${wxCard("Alternate", o.alternate)}
  </div>`;
}
function renderBar() {
  const o = S.ofp;
  if (!o) return;
  $("#b-cs").textContent = o.callsign;
  $("#b-route").textContent = `${o.origin.icao} \u2192 ${o.destination.icao}`;
}
function renderVatsimPill(me) {
  me = me || {};
  const st = { connected: ["ok", "Connected"], prefiled: ["warn", "Prefiled"], "not found": ["", "Not connected"] }[me.status] || ["", "Unknown"];
  $("#p-vatsim").className = "pill " + st[0];
  $("#p-vatsim").textContent = "VATSIM: " + st[1] + (me.status === "connected" && me.plan_callsign ? ` as ${me.callsign}` : "");
  $("#p-vatsim").title = me.status === "connected" ? `Connected as ${me.callsign || "?"}` + (me.plan_callsign ? ` (your SimBrief plan says ${me.plan_callsign}; SkyBrief uses ${me.callsign})` : "") : me.status === "not found" ? "Not on VATSIM yet. Connect in vPilot with your plane in the sim and SkyBrief finds you within 30 seconds." : "";
}
function loadVatsim() {
  return __async(this, null, function* () {
    if (!S.ofp) {
      try {
        renderVatsimPill((yield api("/api/vatsim/me")).own_flight);
      } catch (e) {
      }
      return;
    }
    try {
      S.vatsim = yield api("/api/vatsim");
      renderATC();
      renderVoiceScript();
    } catch (e) {
      $("#atc").innerHTML = `<div class="card">Couldn't reach VATSIM: ${esc(e.message)}</div>`;
    }
  });
}
function linkify(text) {
  return esc(text).replace(/\b((?:https?:\/\/|www\.)[^\s<]+|(?:twitch\.tv|youtube\.com|youtu\.be|discord\.gg|discord\.com)\/[^\s<]+)/gi, (u) => {
    const href = /^https?:/i.test(u) ? u : "https://" + u;
    return `<a href="${href}" target="_blank" rel="noopener noreferrer">${u}</a>`;
  });
}
function ctlNote(c) {
  if (!c.info && !c.hoppie) return "";
  return `<div class="ctl-note">${c.hoppie ? `<span class="pill ok">Text clearance: ${esc(c.hoppie)}</span> ` : ""}${linkify(c.info || "")}</div>`;
}
function onlineFor(logon) {
  const t = Date.parse(logon || "");
  if (!t) return "";
  const m = Math.max(0, Math.round((Date.now() - t) / 6e4));
  return m < 1 ? "just now" : m < 60 ? `${m} min` : `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ""}`;
}
function onlineTag(c) {
  const o = onlineFor(c.logon_time);
  return o ? `<span class="online-for" title="Online since ${esc(new Date(Date.parse(c.logon_time)).toISOString().slice(11, 16))}Z">online ${o}</span>` : "";
}
function atcRow(c) {
  return `<div class="atc"><span class="fac ${esc(c.facility)}">${esc(c.facility)}</span>
    <div><b>${esc(c.callsign)}</b>${c.sector ? ` <span class="hint">\xB7 ${esc(c.sector)}</span>` : ""}<div class="hint">${esc(c.name)}${c.logon_time ? " \xB7 " + onlineTag(c) : ""}</div>${ctlNote(c)}</div>
    <span class="freq">${esc(c.frequency)}</span></div>`;
}
function atisRow(a) {
  return `<div class="atc"><span class="fac ATIS">ATIS</span>
    <div><b>${esc(a.callsign)}</b> <span class="pill mag">Info ${esc(a.code || "?")}</span><div class="hint">${esc(a.text)}</div></div>
    <span class="freq">${esc(a.frequency)}</span></div>`;
}
function aptCard(title, a) {
  if (!a) return "";
  const rows = (a.atis || []).map(atisRow).join("") + (a.controllers || []).map(atcRow).join("");
  return `<div class="card"><h3>${esc(title)} \xB7 ${esc(a.icao)}</h3>${rows || `<div class="empty">No ATC online. Use UNICOM 122.800.</div>`}</div>`;
}
function renderATC() {
  var _a;
  const v = S.vatsim, me = v.own_flight || {};
  renderVatsimPill(me);
  const code = (a) => a && a.atis[0] && a.atis[0].code || "-";
  $("#b-atis-dep").textContent = code(v.departure);
  $("#b-atis-arr").textContent = code(v.arrival);
  (_a = $("#pdc-atis")).value || (_a.value = code(v.departure) === "-" ? "" : code(v.departure));
  const enr = v.enroute.length ? v.enroute.map(atcRow).join("") : `<div class="empty">No centers online along your route right now.</div>`;
  $("#atc").innerHTML = `<div class="grid">
    ${aptCard("Departure", v.departure)}
    <div class="card"><h3>Along your route, in order</h3>${enr}</div>
    ${aptCard("Arrival", v.arrival)}${aptCard("Alternate", v.alternate)}
  </div><div class="hint" style="margin-top:10px">Updated ${esc(v.updated)} \xB7 refreshes every 30 seconds</div>`;
}
function renderVoiceScript() {
  const o = S.ofp, v = S.vatsim;
  if (!o) return;
  const ctl = v && v.clearance;
  const info = $("#pdc-atis").value.trim();
  const stand = $("#pdc-stand").value.trim();
  if (v && !ctl) {
    $("#voice-script").innerHTML = `No ATC covers ${esc(o.origin.icao)} right now, so you don't need a clearance.<br><br>Fly your filed route and announce yourself on <b>Unicom 122.800</b>:<br><br>"${esc(o.origin.name)} traffic, ${esc(spell(o.callsign))}, ${esc(o.aircraft.name || o.aircraft.type)}, departing runway ___, ${esc(o.origin.name)}."`;
    return;
  }
  const who = ctl ? ctl.radio_name : `${o.origin.name} Clearance`;
  const head = ctl ? `${esc(who)} on <b>${esc(ctl.frequency)}</b> <span class="hint">(${esc(ctl.callsign)}, ${esc(ctl.why)})</span>` : `${esc(who)} <span class="hint">(VATSIM not loaded yet)</span>`;
  if (ctl && ctl.hoppie && !$("#pdc-station").dataset.touched) $("#pdc-station").value = ctl.hoppie;
  const atAirport = ctl && ctl.facility !== "DEL" && ctl.facility !== "GND" && ctl.facility !== "TWR" ? ` at ${esc(o.origin.name)}` : "";
  $("#voice-script").innerHTML = `${head}:<br><br>"${esc(who)}, ${esc(spell(o.callsign))}, ${esc(o.aircraft.name || o.aircraft.type)}${stand ? ` at stand ${esc(stand)}` : ""}${atAirport}, IFR to ${esc(o.destination.name)}${info ? `, with information ${esc(PHON[info.toUpperCase()] || info)}` : ""}, request clearance."` + (ctl ? ctlNote(ctl).replace('class="ctl-note"', 'class="ctl-note" style="margin-top:12px"') : "");
}
$("#pdc-station").addEventListener("input", () => {
  $("#pdc-station").dataset.touched = "1";
});
["#pdc-atis", "#pdc-stand"].forEach((s) => $(s).addEventListener("input", renderVoiceScript));
$("#btn-pdc").onclick = () => __async(this, null, function* () {
  try {
    yield api("/api/acars/pdc", { station: $("#pdc-station").value.trim(), stand: $("#pdc-stand").value.trim(), atis: $("#pdc-atis").value.trim() });
    toast("Clearance requested. Replies show up below, usually within a minute or two.");
    loadInbox();
  } catch (e) {
    toast(e.message);
  }
});
$("#btn-check").onclick = () => __async(this, null, function* () {
  const o = S.ofp;
  if (!o) return;
  try {
    const r = yield api("/api/acars/ping", { stations: [o.origin.icao, o.destination.icao, o.alternate.icao].filter(Boolean) });
    $("#pdc-hint").textContent = r.online.length ? `On Hoppie now: ${r.online.join(", ")}` : "No ATC at your airports is on Hoppie right now. Use the voice script.";
  } catch (e) {
    toast(e.message);
  }
});
function parseClearance(t) {
  const u = t.toUpperCase();
  if (!/CLRD|CLEARED|PDC|CLR TO/.test(u)) return null;
  const g = (re) => (u.match(re) || [])[1] || "";
  return {
    C: g(/(?:CLRD|CLEARED)\s+TO\s+(\w{3,4})/),
    R: [g(/VIA\s+([A-Z0-9]+(?:\s+[A-Z]{2,5}\d?)?)/), g(/OFF\s+(?:RWY\s+)?(\w+)/) && "runway " + g(/OFF\s+(?:RWY\s+)?(\w+)/)].filter(Boolean).join(", "),
    A: g(/(?:MAINT(?:AIN)?|CLIMB(?: AND MAINTAIN)?|CLB TO|ALT)\s+(?:FL)?\s*(\d{3,5})/),
    F: g(/(?:NEXT FREQ|DEP FREQ|FREQ)\s+(\d{3}\.\d{1,3})/),
    T: g(/(?:SQUAWK|SQK|SQ)\s+(\d{4})/)
  };
}
function msgHTML(m) {
  const c = m.dir === "in" ? parseClearance(m.text) : null;
  const craft = c ? `<div class="craft">${[["C", "Clearance limit", c.C], ["R", "Route", c.R], ["A", "Altitude", c.A], ["F", "Frequency", c.F], ["T", "Transponder", c.T]].map(([k, n, v]) => `<div class="cr"><b>${k}</b><span>${n}: <span class="v">${esc(v || "-")}</span></span></div>`).join("")}</div>` : "";
  let btns = "";
  if (m.dir === "in" && m.type === "cpdlc" && m.needs) {
    const opts = { WU: ["WILCO", "UNABLE"], AN: ["AFFIRM", "NEGATIVE"], R: ["ROGER", "UNABLE"], Y: ["ROGER"] }[m.needs] || [];
    btns = `<div class="row" style="margin-top:8px">${opts.map((o) => `<button class="small" data-st="${esc(m.station)}" data-re="${esc(m.num)}" data-txt="${o}">${o}</button>`).join("")}</div>`;
  }
  return `<div class="msg ${m.dir}"><div class="meta"><span>${m.dir === "in" ? "From" : "To"} ${esc(m.station)} \xB7 ${esc(m.type)}</span><span>${esc(m.time)}</span></div>
    <div class="body">${esc(m.text)}</div>${craft}${btns}</div>`;
}
function loadInbox() {
  return __async(this, null, function* () {
    try {
      const r = yield api("/api/acars/inbox");
      const msgs = r.messages || [];
      $("#inbox").innerHTML = msgs.length ? msgs.slice().reverse().map(msgHTML).join("") : `<div class="empty">No messages yet.</div>`;
      const incoming = msgs.filter((m) => m.dir === "in");
      if (S.inboxCount >= 0 && incoming.length > S.inboxCount) newMessage(incoming[incoming.length - 1]);
      S.inboxCount = incoming.length;
    } catch (e) {
    }
  });
}
$("#inbox").addEventListener("click", (e) => __async(this, null, function* () {
  const b = e.target.closest("button[data-txt]");
  if (!b) return;
  try {
    yield api("/api/acars/reply", { station: b.dataset.st, reply_to: b.dataset.re, text: b.dataset.txt });
    loadInbox();
  } catch (err) {
    toast(err.message);
  }
}));
function chime() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    [880, 1320].forEach((hz, i) => {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.frequency.value = hz;
      o.connect(g);
      g.connect(ctx.destination);
      const t = ctx.currentTime + i * 0.18;
      g.gain.setValueAtTime(1e-4, t);
      g.gain.exponentialRampToValueAtTime(0.25, t + 0.02);
      g.gain.exponentialRampToValueAtTime(1e-4, t + 0.3);
      o.start(t);
      o.stop(t + 0.32);
    });
  } catch (e) {
  }
}
function speak(text) {
  if (!("speechSynthesis" in window) || !text) return;
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.rate = 1.05;
  speechSynthesis.speak(u);
}
function newMessage(m) {
  if (S.settings.chime) chime();
  if (S.settings.read_aloud) speak(`Message from ${m.station}. ${m.text}`);
  toast(`New message from ${m.station}`);
  const tab = $("#tab-acars");
  if (!tab.classList.contains("active") && !tab.querySelector(".dot")) tab.insertAdjacentHTML("beforeend", '<span class="dot"></span>');
  tab.classList.remove("flash");
  void tab.offsetWidth;
  tab.classList.add("flash");
}
const PLANE = "M16 1C17.2 1 17.8 3 17.8 5L17.8 12L29 19L29 21L17.8 17.5L17.5 25L21.5 28.5L21.5 30L16 28.8L10.5 30L10.5 28.5L14.5 25L14.2 17.5L3 21L3 19L14.2 12L14.2 5C14.2 3 14.8 1 16 1Z";
const planeIcon = (hdg, color, size) => L.divIcon({
  className: "",
  iconSize: [size, size],
  iconAnchor: [size / 2, size / 2],
  html: `<svg width="${size}" height="${size}" viewBox="0 0 32 32" style="transform:rotate(${hdg || 0}deg)"><path d="${PLANE}" fill="${color}" stroke="#0b0f14" stroke-width="1"/></svg>`
});
const FAC_COLOR = { DEL: "#5cd0f0", GND: "#5cd0f0", TWR: "#ff6b6b", APP: "#ffb347" };
const M = {};
function initMap() {
  if (S.mapReady) {
    setTimeout(() => M.map.invalidateSize(), 50);
    return;
  }
  S.mapReady = true;
  M.map = L.map("map", { zoomControl: true, worldCopyJump: true, preferCanvas: true }).setView([34.4, -116.2], 7);
  M.bases = {
    dark: L.featureGroup([
      L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}", { attribution: "\xA9 Esri", maxZoom: 16 }),
      L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}", { maxZoom: 16 })
    ]),
    sat: L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", { attribution: "\xA9 Esri", maxZoom: 18 }),
    terrain: L.tileLayer("https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", { attribution: "\xA9 OpenTopoMap \xA9 OpenStreetMap", maxZoom: 17 })
  };
  M.bases.dark.addTo(M.map);
  $("#basemap").onchange = (e) => {
    Object.values(M.bases).forEach((b) => M.map.removeLayer(b));
    M.bases[e.target.value].addTo(M.map).bringToBack();
  };
  M.sectors = L.layerGroup().addTo(M.map);
  M.route = L.layerGroup().addTo(M.map);
  M.centers = L.layerGroup().addTo(M.map);
  M.airports = L.layerGroup().addTo(M.map);
  M.traffic = L.layerGroup().addTo(M.map);
  M.me = L.marker([0, 0], { icon: planeIcon(0, "#3ee07f", 34), zIndexOffset: 1e3 });
  [["#l-route", "route"], ["#l-centers", "centers"], ["#l-airports", "airports"], ["#l-traffic", "traffic"]].forEach(([id, k]) => $(id).addEventListener("change", (e) => e.target.checked ? M[k].addTo(M.map) : M.map.removeLayer(M[k])));
  M.map.on("dragstart", () => $("#l-follow").checked = false);
  const zl = () => $("#map").classList.toggle("lowzoom", M.map.getZoom() < 7);
  M.map.on("zoomend", zl);
  zl();
  api("/api/sectors").then((g) => L.geoJSON(g, { interactive: false, style: { color: "#2a3644", weight: 1, fill: false } }).addTo(M.sectors)).catch(() => {
  });
  setTimeout(() => M.map.invalidateSize(), 50);
  drawRoute();
  loadMapLayers();
  setInterval(loadMapLayers, 3e4);
}
function drawRoute() {
  var _a;
  if (!S.ofp || !M.route) return;
  M.route.clearLayers();
  const pts = S.ofp.route_points.filter((p) => p.lat || p.lon);
  if (!pts.length) return;
  const line = L.polyline(pts.map((p) => [p.lat, p.lon]), { color: "#ff5ce6", weight: 3 }).addTo(M.route);
  pts.filter((p) => p.type !== "apt").forEach((p) => L.circleMarker([p.lat, p.lon], { radius: 3, color: "#ff5ce6", fillColor: "#0b0f14", fillOpacity: 1, weight: 2 }).bindTooltip(p.ident, { permanent: true, direction: "right", className: "lbl wpt", offset: [6, 0] }).addTo(M.route));
  if (!((_a = S.sim) == null ? void 0 : _a.connected)) M.map.fitBounds(line.getBounds(), { padding: [40, 40] });
}
function loadMapLayers(fresh) {
  return __async(this, null, function* () {
    const btn = $("#l-refresh");
    if (fresh) {
      btn.disabled = true;
      btn.textContent = "\u27F3 Refreshing\u2026";
    }
    try {
      const d = yield api("/api/map" + (fresh ? "?fresh=1" : ""));
      const up = Date.parse(d.updated || "");
      $("#l-updated").textContent = up ? `VATSIM data from ${new Date(up).toISOString().slice(11, 19)}Z` : "";
      M.centers.clearLayers();
      M.airports.clearLayers();
      M.traffic.clearLayers();
      L.geoJSON(d.centers, {
        style: (f) => ({ color: f.properties.fss ? "#5cd0f0" : "#3ee07f", weight: 1.5, fillOpacity: 0.08 }),
        onEachFeature: (f, layer) => {
          const p = f.properties;
          layer.bindTooltip(`${p.callsign} ${p.frequency}`, { permanent: true, direction: "center", className: "lbl" });
          layer.bindPopup(`<b>${esc(p.callsign)}</b> \xB7 ${esc(p.frequency)}<br>${esc(p.sector)}<br><span class="hint">${esc(p.name)}</span>` + (p.logon_time ? `<br>${onlineTag(p)}` : "") + (p.info ? `<div class="ctl-note" style="max-width:280px">${linkify(p.info)}</div>` : ""));
        }
      }).addTo(M.centers);
      d.airports.forEach((a) => {
        const facs = [...new Set(a.controllers.map((c) => c.facility))].sort((x, y) => ["DEL", "GND", "TWR", "APP"].indexOf(x) - ["DEL", "GND", "TWR", "APP"].indexOf(y));
        if (facs.includes("APP")) L.circle([a.lat, a.lon], { radius: 40 * 1852, color: "#ffb347", weight: 1, dashArray: "4 6", fillOpacity: 0.03, interactive: false }).addTo(M.airports);
        const boxes = facs.map((f) => `<span style="background:${FAC_COLOR[f]};color:#0b0f14;font:700 10px var(--mono);padding:0 3px;border-radius:3px;margin-right:1px">${f[0]}</span>`).join("") + (a.atis ? `<span style="background:#ff5ce6;color:#0b0f14;font:700 10px var(--mono);padding:0 3px;border-radius:3px">${esc(a.atis)}</span>` : "");
        L.marker([a.lat, a.lon], { icon: L.divIcon({ className: "", iconSize: [80, 16], iconAnchor: [-6, 8], html: `<div style="white-space:nowrap"><b style="font:600 11px var(--mono);color:#e6edf3;margin-right:4px">${esc(a.icao)}</b>${boxes}</div>` }) }).bindPopup(`<b>${esc(a.icao)}</b> ${esc(a.name)}<br>` + a.controllers.map((c) => `${esc(c.callsign)} <b style="color:var(--green)">${esc(c.frequency)}</b>${c.logon_time ? ` \xB7 ${onlineTag(c)}` : ""}`).join("<br>")).addTo(M.airports);
        L.circleMarker([a.lat, a.lon], { radius: 4, color: "#e6edf3", weight: 1, fillColor: FAC_COLOR[facs[facs.length - 1]] || "#888", fillOpacity: 1 }).addTo(M.airports);
      });
      d.traffic.forEach((t) => L.marker([t.lat, t.lon], { icon: planeIcon(t.hdg, "#c9d3dd", 20) }).bindTooltip(`${t.callsign} ${t.type} ${Math.round((t.alt || 0) / 100)}`, { direction: "right", className: "lbl", offset: [8, 0] }).bindPopup(`<b>${esc(t.callsign)}</b> ${esc(t.type)}<br>${esc(t.dep)} \u2192 ${esc(t.arr)}<br>${fmt(t.alt)} ft \xB7 ${t.gs} kt`).addTo(M.traffic));
    } catch (e) {
      if (fresh) $("#l-updated").textContent = "Couldn't reach VATSIM. Try again in a moment.";
    } finally {
      btn.disabled = false;
      btn.textContent = "\u27F3 Refresh";
    }
  });
}
$("#l-refresh").onclick = () => loadMapLayers(true);
const ITEM_LABEL = {
  altitude_ft: "Altitude",
  flight_level: "FL",
  heading: "Heading",
  speed_kt: "Speed",
  squawk: "Squawk",
  frequency: "Freq",
  next_station: "Contact",
  runway: "Runway",
  clearance_limit: "Cleared to",
  route: "Route",
  direct_to: "Direct",
  approach: "Approach",
  taxi: "Taxi"
};
let AI_SEEN = -1;
function pollAI() {
  return __async(this, null, function* () {
    let a;
    try {
      a = yield api("/api/ai");
    } catch (e) {
      return;
    }
    const rd = a.ready || {};
    $("#as-hint").textContent = rd.assistant ? rd.speech ? "You can also ask out loud: hold your copilot button and just talk." : "Add an OpenAI key too, to ask out loud." : "Add your Anthropic API key in Settings \u2192 AI features to use the assistant.";
    const u = a.usage || {};
    if ($("#s-usage")) $("#s-usage").textContent = u.chat_in || u.stt_seconds || u.tts_chars ? `This session: ${Math.round((u.chat_in || 0) / 1e3)}k + ${Math.round((u.chat_out || 0) / 1e3)}k tokens, ${Math.round(u.stt_seconds || 0)} s of audio, ${u.tts_chars || 0} voice characters.` : "";
    const chat = a.chat || [];
    if (chat.length) $("#as-log").innerHTML = chat.map((m) => `<div class="as-msg ${m.role}">${esc(m.text)}${m.commands && m.commands.length ? `<div class="cmds">\u2192 ${m.commands.map(esc).join(" \xB7 ")}</div>` : ""}</div>`).join("");
    const st = a.listener || {};
    $("#rl-state").textContent = S.settings.demo ? "Demo" : !(a.ready || {}).listener ? "Needs AI keys" : !a.listener_on ? "Turned off" : st.error ? "Problem" : st.state === "listening" ? "Listening" : "Starting";
    $("#rl-state").className = "pill " + (st.state === "listening" && (a.ready || {}).listener ? "ok" : "");
    $("#rl-state").title = st.error || st.device || "";
    const chrono = a.atc_log || [];
    let lastAtc = null;
    chrono.forEach((e) => {
      if (e.kind === "atc") lastAtc = e;
      else if (e.check && lastAtc) lastAtc.check = e.check;
    });
    const log = chrono.slice().reverse();
    if (log.length) {
      $("#rl-log").innerHTML = log.map((e) => {
        const check = e.check || {};
        const items = Object.entries(e.items || {}).map(([k, v]) => `<span class="${check[k] === false ? "bad" : ""}">${esc(ITEM_LABEL[k] || k)} ${esc(v)}</span>`).join("");
        const bad = e.kind === "readback" && e.status.startsWith("check");
        const good = e.status === "readback correct" || e.status === "read back";
        return `<div class="rl rl-${e.kind} ${bad ? "bad" : ""} ${good ? "good" : ""}"><div class="meta"><span>${e.kind === "atc" ? esc(e.station || "ATC") : "Your readback"}</span><span>${esc(e.time)} \xB7 ${esc(e.status)}</span></div>
        <div class="body">${esc(e.text)}</div>${items ? `<div class="items">${items}</div>` : ""}${e.set ? `<div class="hint">Set: ${e.set.map(esc).join(", ")}</div>` : ""}</div>`;
      }).join("");
    }
    const n = (a.atc_log || []).filter((e) => e.kind === "atc").length;
    if (AI_SEEN >= 0 && n > AI_SEEN) {
      if (S.settings.chime) chime();
      const tab = $("#tab-acars");
      if (!tab.classList.contains("active") && !tab.querySelector(".dot")) tab.insertAdjacentHTML("beforeend", '<span class="dot"></span>');
      tab.classList.remove("flash");
      void tab.offsetWidth;
      tab.classList.add("flash");
    }
    AI_SEEN = n;
  });
}
$("#as-send").onclick = () => __async(this, null, function* () {
  const text = $("#as-text").value.trim();
  if (!text) return;
  $("#as-text").value = "";
  $("#as-log").insertAdjacentHTML("beforeend", `<div class="as-msg user">${esc(text)}</div><div class="as-msg assistant">\u2026</div>`);
  try {
    yield api("/api/assistant", { text });
  } catch (e) {
    toast(e.message);
  }
  pollAI();
});
$("#as-text").addEventListener("keydown", (e) => {
  if (e.key === "Enter") $("#as-send").click();
});
$("#as-clear").onclick = () => __async(this, null, function* () {
  yield api("/api/assistant/clear", {});
  $("#as-log").innerHTML = "";
  pollAI();
});
$("#s-keysave").onclick = () => __async(this, null, function* () {
  const body = {};
  if ($("#s-akey").value.trim()) body.anthropic_key = $("#s-akey").value.trim();
  if ($("#s-okey").value.trim()) body.openai_key = $("#s-okey").value.trim();
  try {
    yield api("/api/settings", body);
  } catch (e) {
    $("#s-keymsg").textContent = e.message;
    $("#s-keymsg").style.color = "var(--red)";
    return;
  }
  $("#s-akey").value = "";
  $("#s-okey").value = "";
  $("#s-keymsg").style.color = "";
  $("#s-keymsg").textContent = "Saved. Keys stay on this PC. Press Test keys to check them.";
  yield loadSettings();
  pollAI();
});
$("#s-keytest").onclick = () => __async(this, null, function* () {
  $("#s-keymsg").textContent = "Testing\u2026";
  const r = yield api("/api/ai/test", {});
  $("#s-keymsg").textContent = Object.keys(r).length ? Object.entries(r).map(([k, v]) => `${k === "anthropic" ? "Anthropic" : "OpenAI"}: ${v}`).join(" \xB7 ") : "Add a key first.";
});
function loadAIOptions() {
  return __async(this, null, function* () {
    var _a;
    try {
      const o = yield api("/api/ai/options");
      $("#s-aildev").innerHTML = `<option value="">Windows default output</option>` + o.outputs.map((d) => `<option value="${d.id}">${esc(d.name)}</option>`).join("");
      $("#s-natv").innerHTML = o.voices.map((v) => `<option value="${esc(v.id)}">${esc(v.name)}</option>`).join("");
      const s = S.settings;
      $("#s-ail").checked = s.ai_listener !== false;
      $("#s-rec").checked = s.radio_record !== false;
      $("#s-aiauto").checked = s.ai_autofill !== false;
      $("#s-nat").checked = s.natural_voice !== false;
      $("#s-natv").value = s.natural_voice_name || "onyx";
      $("#s-aildev").value = (_a = s.ai_listener_device) != null ? _a : "";
      renderVp(s);
      $("#s-akey").placeholder = s.anthropic_key ? "Saved (type to replace)" : "sk-ant-\u2026";
      $("#s-okey").placeholder = s.openai_key ? "Saved (type to replace)" : "sk-\u2026";
      const bad = s.anthropic_key_problem || s.openai_key_problem;
      if (bad) {
        $("#s-keymsg").textContent = "Your saved key has a problem: " + bad;
        $("#s-keymsg").style.color = "var(--red)";
      }
    } catch (e) {
    }
  });
}
function renderVp(p) {
  $("#s-vpbtn").textContent = p.vp_key ? `Key: ${p.vp_key}` : p.vp_button != null ? `${p.vp_device || "Joystick"}, button ${p.vp_button + 1}` : "Not set";
}
$("#s-vpbind").onclick = () => __async(this, null, function* () {
  yield api("/api/ptt/bind", { which: "vpilot" });
  $("#s-vpbtn").textContent = "Press it now\u2026";
  const t = setInterval(() => __async(this, null, function* () {
    const p = yield api("/api/ptt");
    if (!p.binding) {
      clearInterval(t);
      renderVp(p);
    }
  }), 500);
});
["#s-ail", "#s-rec", "#s-aiauto", "#s-nat", "#s-natv", "#s-aildev"].forEach((id) => $(id).addEventListener("change", () => api("/api/settings", {
  ai_listener: $("#s-ail").checked,
  radio_record: $("#s-rec").checked,
  ai_autofill: $("#s-aiauto").checked,
  natural_voice: $("#s-nat").checked,
  natural_voice_name: $("#s-natv").value,
  ai_listener_device: $("#s-aildev").value === "" ? null : +$("#s-aildev").value
}).then(loadSettings)));
const PB = { sig: "", audio: null };
function fmtSecs(s) {
  return s >= 60 ? `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}` : `${Math.round(s * 10) / 10}s`;
}
function pbPlay(body) {
  return __async(this, null, function* () {
    try {
      const r = yield api("/api/radio/play", body);
      if (!r.here) {
        if (PB.audio) PB.audio.pause();
        PB.audio = new Audio(`/api/radio/${r.id}.wav`);
        PB.audio.play().catch(() => {
        });
      }
      document.querySelectorAll(".pb-row.playing").forEach((e) => e.classList.remove("playing"));
      const row = document.querySelector(`.pb-row[data-id="${r.id}"]`);
      if (row) {
        row.classList.add("playing");
        setTimeout(() => row.classList.remove("playing"), 4e3);
      }
    } catch (e) {
      $("#pb-state").textContent = e.message.includes("Nothing") ? "Nothing yet" : "Can't play";
    }
  });
}
function loadRadio() {
  return __async(this, null, function* () {
    let r;
    try {
      r = yield api("/api/radio");
    } catch (e) {
      return;
    }
    const st = r.error ? ["", "Problem"] : !r.record ? ["", "Off"] : r.state === "off" ? ["", "Starts when you fly"] : ["ok", "Recording"];
    $("#pb-state").className = "pill " + st[0];
    $("#pb-state").textContent = st[1];
    $("#pb-state").title = r.error || "";
    const only = $("#pb-only").checked;
    const list = (r.recordings || []).filter((x) => !only || x.to_us);
    const sig = only + "|" + list.map((x) => x.id + x.text + x.to_us).join(",");
    if (sig === PB.sig) return;
    PB.sig = sig;
    if (!list.length) {
      $("#pb-list").innerHTML = `<div class="empty">${only ? "No calls to you yet." : "Nothing recorded yet. While you fly, SkyBrief keeps every transmission you hear on frequency, and your own, for 30 minutes so you can hear them again."}</div>`;
      return;
    }
    $("#pb-list").innerHTML = list.map((x) => {
      const who = x.kind === "you" ? "You" : x.to_us ? (x.station || "ATC") + " \u2192 you" : x.station || "On frequency";
      return `<div class="pb-row ${x.kind === "you" ? "you" : x.to_us ? "tome" : ""}" data-id="${x.id}">
      <button class="pb-play" data-id="${x.id}" aria-label="Play">\u25B6</button>
      <div class="pb-main"><div class="meta"><span>${esc(who)}</span><span>${esc(x.time)} \xB7 ${fmtSecs(x.seconds)}</span></div>
      <div class="pb-text">${x.text ? esc(x.text) : `<span class="dim">${x.kind === "you" ? "Your transmission" : "Transmission"} (add an AI key to see the words)</span>`}</div></div></div>`;
    }).join("");
  });
}
$("#pb-list").addEventListener("click", (e) => {
  const b = e.target.closest(".pb-play");
  if (b) pbPlay({ id: +b.dataset.id });
});
$("#pb-last-me").onclick = () => pbPlay({ last: "to_me" });
$("#pb-last").onclick = () => pbPlay({ last: "radio" });
$("#pb-last-you").onclick = () => pbPlay({ last: "you" });
$("#pb-only").onchange = () => {
  PB.sig = "";
  loadRadio();
};
$("#pb-clear").onclick = () => __async(this, null, function* () {
  yield api("/api/radio/clear", {});
  PB.sig = "";
  loadRadio();
});
const WZ = { step: 0, n: 7 };
function wzShow(i) {
  WZ.step = Math.max(0, Math.min(WZ.n - 1, i));
  document.querySelectorAll(".wz-step").forEach((el) => el.classList.toggle("active", +el.dataset.step === WZ.step));
  $("#wz-dots").innerHTML = Array.from({ length: WZ.n }, (_, k) => `<i class="${k < WZ.step ? "done" : k === WZ.step ? "on" : ""}"></i>`).join("");
  $("#wz-back").style.visibility = WZ.step ? "visible" : "hidden";
  $("#wz-next").textContent = WZ.step === WZ.n - 1 ? "Start flying" : WZ.step === 0 ? "Let's go" : "Next";
  if (WZ.step === 3) msfsStatus("#wz-msfs");
  if (WZ.step === 4) loadCopilotOptions().then(() => {
    $("#wz-mic").innerHTML = $("#ptt-mic").innerHTML;
    $("#wz-mic").value = $("#ptt-mic").value;
  });
}
function wzSaveStep() {
  return __async(this, null, function* () {
    const st = WZ.step;
    if (st === 1 && ($("#wz-sbuser").value || $("#wz-sbid").value)) yield api("/api/settings", { simbrief_user: $("#wz-sbuser").value.trim(), simbrief_id: $("#wz-sbid").value.trim() });
    if (st === 2 && $("#wz-hoppie").value.trim()) yield api("/api/settings", { hoppie_logon: $("#wz-hoppie").value.trim() });
    if (st === 4) yield api("/api/settings", { ptt_mic: $("#wz-mic").value === "" ? null : +$("#wz-mic").value });
    if (st === 5) {
      const b = {};
      if ($("#wz-akey").value.trim()) b.anthropic_key = $("#wz-akey").value.trim();
      if ($("#wz-okey").value.trim()) b.openai_key = $("#wz-okey").value.trim();
      if (Object.keys(b).length) yield api("/api/settings", b);
    }
  });
}
function wzFinish() {
  return __async(this, null, function* () {
    yield api("/api/settings", { setup_done: true });
    $("#wizard").style.display = "none";
    yield loadSettings();
    loadOFP(true);
    if (!S.settings.tour_done) tourStart();
  });
}
$("#wz-next").onclick = () => __async(this, null, function* () {
  try {
    yield wzSaveStep();
  } catch (e) {
    toast(e.message);
  }
  if (WZ.step === WZ.n - 1) return wzFinish();
  wzShow(WZ.step + 1);
});
$("#wz-back").onclick = () => wzShow(WZ.step - 1);
$("#wz-skip").onclick = wzFinish;
$("#wz-sbtest").onclick = () => __async(this, null, function* () {
  $("#wz-sbmsg").textContent = "Checking\u2026";
  try {
    const r = yield api("/api/simbrief/test", { user: $("#wz-sbuser").value.trim(), id: $("#wz-sbid").value.trim() });
    $("#wz-sbmsg").textContent = "Found it. Latest plan: " + r.flight;
  } catch (e) {
    $("#wz-sbmsg").textContent = e.message;
  }
});
$("#wz-bind").onclick = () => __async(this, null, function* () {
  yield api("/api/ptt/bind", { which: "copilot" });
  $("#wz-btn").textContent = "Press the button now\u2026";
  const t = setInterval(() => __async(this, null, function* () {
    const p = yield api("/api/ptt");
    if (!p.binding) {
      clearInterval(t);
      $("#wz-btn").textContent = p.button != null ? `${p.device || "Joystick"}, button ${p.button + 1}` : p.error || "Not set";
    }
  }), 500);
  setTimeout(() => clearInterval(t), 3e4);
});
$("#wz-voice").onclick = () => api("/api/copilot/test-voice", {});
function msfsStatus(target) {
  return __async(this, null, function* () {
    try {
      const m = yield api("/api/msfs");
      const parts = [];
      if (!m.msfs_found) parts.push("MSFS 2024 not found on this PC. Start it once, then come back.");
      else {
        parts.push(`EFB app: <b>${m.efb_installed ? "installed" : "not installed"}</b>`);
        parts.push(`Toolbar button: <b>${m.panel_installed ? "installed" : m.panel_compiled ? "not installed" : "not included in this build"}</b>`);
        parts.push(`Starts with MSFS: <b>${m.autostart ? "yes" : "no"}</b>`);
      }
      $(target).innerHTML = parts.join("<br>");
      if ($("#ms-auto")) $("#ms-auto").checked = !!m.autostart;
      return m;
    } catch (e) {
      $(target).textContent = e.message;
    }
  });
}
function msfsInstall(msg, auto) {
  return __async(this, null, function* () {
    $(msg).textContent = "Working\u2026";
    try {
      const r = yield api("/api/msfs/install", {});
      if (auto !== void 0) yield api("/api/msfs/autostart", { on: auto });
      $(msg).textContent = `Added: ${r.installed.join(" and ")}. Restart MSFS to see it.`;
    } catch (e) {
      $(msg).textContent = e.message;
    }
  });
}
$("#wz-msfsgo").onclick = () => __async(this, null, function* () {
  yield msfsInstall("#wz-msfsmsg", $("#wz-auto").checked);
  msfsStatus("#wz-msfs");
});
$("#ms-install").onclick = () => __async(this, null, function* () {
  yield msfsInstall("#ms-msg");
  msfsStatus("#ms-status");
});
$("#ms-auto").onchange = (e) => __async(this, null, function* () {
  try {
    yield api("/api/msfs/autostart", { on: e.target.checked });
    $("#ms-msg").textContent = e.target.checked ? "SkyBrief will start with MSFS." : "Auto-start is off.";
  } catch (err) {
    $("#ms-msg").textContent = err.message;
    e.target.checked = !e.target.checked;
  }
});
$("#rerun-setup").onclick = () => {
  $("#wizard").style.display = "flex";
  wzShow(0);
};
let ACCT = null;
function loadAccount() {
  return __async(this, null, function* () {
    try {
      ACCT = yield api("/api/account");
    } catch (e) {
      return;
    }
    $("#acct-out").style.display = ACCT.signed_in ? "none" : "";
    $("#acct-in").style.display = ACCT.signed_in ? "" : "none";
    $("#a-who").textContent = ACCT.email || "-";
    $("#a-register").onclick = (e) => {
      e.preventDefault();
      window.open(ACCT.cloud_url + "/login.html?mode=register");
    };
  });
}
function acct(path, body, okMsg) {
  return __async(this, null, function* () {
    var _a;
    $("#a-msg").textContent = "Working\u2026";
    try {
      const r = yield api(path, body || {});
      $("#a-msg").textContent = okMsg ? okMsg.replace("{n}", (_a = r.synced) != null ? _a : "") : "";
    } catch (e) {
      $("#a-msg").textContent = e.message;
    }
    loadAccount();
  });
}
$("#a-signin").onclick = () => acct("/api/account/signin", { email: $("#a-email").value, password: $("#a-pw").value }, "Signed in");
$("#a-browser").onclick = () => acct("/api/account/signin-browser", {}, "Finish signing in in your browser. This updates by itself.");
$("#a-signout").onclick = () => acct("/api/account/signout", {}, "Signed out");
$("#a-sync").onclick = () => acct("/api/account/refresh", {}, "Synced {n} new flight(s)");
$("#bug-send").onclick = () => __async(this, null, function* () {
  const text = $("#bug-text").value.trim();
  if (text.length < 5) {
    $("#bug-msg").textContent = "Tell us what went wrong first.";
    return;
  }
  $("#bug-msg").textContent = "Sending\u2026";
  try {
    const r = yield api("/api/bug", { text });
    $("#bug-msg").textContent = `Sent (report #${r.id}). Thanks!`;
    $("#bug-text").value = "";
  } catch (e) {
    $("#bug-msg").textContent = e.message;
  }
});
const CHK_LABEL = { ok: "OK", warn: "CHECK", fail: "PROBLEM", off: "OFF" };
$("#check-run").onclick = () => __async(this, null, function* () {
  $("#check-run").disabled = true;
  $("#check-msg").textContent = "Checking\u2026 (a few seconds)";
  $("#check-out").innerHTML = "";
  try {
    const r = yield api("/api/check", {});
    const order = { fail: 0, warn: 1, ok: 2, off: 3 };
    $("#check-out").innerHTML = r.results.slice().sort((a, b) => order[a.status] - order[b.status]).map((x) => `<div class="chk ${x.status}"><span class="st">${CHK_LABEL[x.status]}</span><b>${esc(x.name)}</b><span class="d" style="grid-column:2">${esc(x.detail)}</span>${x.fix ? `<span class="fx">${esc(x.fix)}</span>` : ""}</div>`).join("");
    const n = r.results.filter((x) => x.status === "fail").length, w = r.results.filter((x) => x.status === "warn").length;
    $("#check-msg").textContent = n ? `${n} problem${n > 1 ? "s" : ""} to fix.` : w ? `Looks good. ${w} thing${w > 1 ? "s" : ""} worth a look.` : "Everything looks good.";
  } catch (e) {
    $("#check-msg").textContent = e.message;
  }
  $("#check-run").disabled = false;
});
$("#logs-open").onclick = () => __async(this, null, function* () {
  try {
    const r = yield api("/api/logs/open", {});
    if (!r.ok) $("#bug-msg").textContent = "Log folder: " + r.path;
  } catch (e) {
    $("#bug-msg").textContent = e.message;
  }
});
const TOUR = [
  { title: "Welcome to SkyBrief", body: `<p>Here's a one-minute tour of what each screen does.</p>
      <p>You can bring it back any time with <b>? Tour</b> at the top, or in Settings.</p>
      <p class="hint">Tip: use the arrow keys to move through it, Esc to close.</p>` },
  { el: "#bar", title: "The top bar", body: `<p>Always visible: your callsign, route, and the current <b>ATIS letters</b> for departure and arrival.</p>
      <p>The <b>Sim</b> and <b>VATSIM</b> lights turn green when SkyBrief can see MSFS and your VATSIM connection.</p>` },
  { tab: "brief", el: "#tabs [data-v=brief]", title: "Briefing", body: `<p>Your latest SimBrief plan in plain English: route, weather decoded, fuel, weights and winds.</p>
      <p>Made a new plan in SimBrief? Press <b>Refresh plan</b>.</p>` },
  { tab: "atc", el: "#tabs [data-v=atc]", title: "ATC", body: `<p>Who's online on VATSIM along your route, in the order you'll meet them, with frequencies and ATIS.</p>` },
  { tab: "acars", el: "#tabs [data-v=acars]", title: "Clearance", body: `<p>Request your clearance <b>by text</b> (Hoppie), or get a ready-to-read <b>voice script</b>.</p>
      <p>A dot appears on this tab when a message arrives.</p>` },
  { tab: "checklist", el: "#tabs [data-v=checklist]", title: "Checklist", body: `<p>Shows the checklist for your current phase of flight and moves on by itself.</p>
      <p>Click items to tick them. Press <b>Edit</b> to make it your own.</p>` },
  { tab: "map", el: "#tabs [data-v=map]", title: "Map", body: `<p>You, your route, nearby VATSIM traffic, and which controllers are covering which airspace.</p>` },
  { tab: "copilot", el: "#tabs [data-v=copilot]", title: "Copilot", body: `<p>Makes the callouts, watches for mistakes, and does routine jobs like lights and altimeter.</p>
      <p>Hold your push-to-talk button and say things like <span class="say">"gear down"</span>, <span class="say">"flaps fifteen"</span> or <span class="say">"heading two seven zero"</span>.</p>` },
  { tab: "logbook", el: "#tabs [data-v=logbook]", title: "Logbook", body: `<p>Every flight is logged on its own, from takeoff to landing.</p>
      <p>You get a landing grade from <b>A+</b> to <b>F</b> and a replay of the approach.</p>` },
  { tab: "settings", el: "#tabs [data-v=settings]", title: "Settings", body: `<p>Your SimBrief name, voice, units, push-to-talk, putting SkyBrief inside MSFS, and optional AI features with your own keys.</p>
      <p>Something not working? Press <b>Check my setup</b> here first. <b>Report a problem</b> is here too.</p>` },
  { title: "You're ready", body: `<p>Plan in SimBrief, open MSFS, and SkyBrief does the rest.</p>
      <p>Look for SkyBrief in the <b>MSFS toolbar</b> and on the <b>EFB</b> too.</p><p>Have a good flight. \u2708</p>`, last: true }
];
const TR = { i: 0, from: "brief" };
function tourPlace() {
  const st = TOUR[TR.i], card = $("#tour-card"), spot = $("#tour-spot"), root = $("#tour");
  const el = st.el && document.querySelector(st.el);
  if (el && !TR.scrolled) {
    TR.scrolled = true;
    el.scrollIntoView({ block: "nearest", inline: "center" });
    setTimeout(tourPlace, 120);
  }
  const r = el && el.getBoundingClientRect();
  const visible = r && r.width > 0 && r.height > 0;
  root.classList.toggle("center", !visible);
  const cw = card.offsetWidth, ch = card.offsetHeight, vw = window.innerWidth, vh = window.innerHeight;
  if (!visible) {
    card.style.left = (vw - cw) / 2 + "px";
    card.style.top = Math.max(12, (vh - ch) / 2) + "px";
    return;
  }
  const p = 6;
  Object.assign(spot.style, { left: r.left - p + "px", top: r.top - p + "px", width: r.width + p * 2 + "px", height: r.height + p * 2 + "px" });
  let top = r.bottom + 14;
  if (top + ch > vh - 12) top = Math.max(12, r.top - ch - 14);
  const left = Math.min(Math.max(12, r.left + r.width / 2 - cw / 2), vw - cw - 12);
  card.style.left = left + "px";
  card.style.top = top + "px";
}
function tourShow(i) {
  TR.i = Math.max(0, Math.min(TOUR.length - 1, i));
  const st = TOUR[TR.i];
  if (st.tab) showTab(st.tab);
  TR.scrolled = false;
  $("#tour-title").textContent = st.title;
  $("#tour-body").innerHTML = st.body;
  $("#tour-count").textContent = TR.i === 0 ? "Quick tour" : st.last ? "Done" : `${TR.i} of ${TOUR.length - 2}`;
  $("#tour-back").style.visibility = TR.i ? "visible" : "hidden";
  $("#tour-skip").style.visibility = st.last ? "hidden" : "visible";
  $("#tour-next").textContent = st.last ? "Start flying" : TR.i === 0 ? "Show me" : "Next";
  requestAnimationFrame(tourPlace);
  $("#tour-next").focus();
}
function tourStart() {
  var _a;
  if (document.body.classList.contains("insim")) return;
  TR.from = ((_a = (document.querySelector("#tabs button.active") || {}).dataset) == null ? void 0 : _a.v) || "brief";
  $("#tour").classList.add("on");
  tourShow(0);
}
function tourEnd() {
  return __async(this, null, function* () {
    $("#tour").classList.remove("on");
    showTab(TR.i === TOUR.length - 1 ? "brief" : TR.from);
    try {
      yield api("/api/settings", { tour_done: true });
      S.settings.tour_done = true;
    } catch (e) {
    }
  });
}
$("#tour-next").onclick = () => TOUR[TR.i].last ? tourEnd() : tourShow(TR.i + 1);
$("#tour-back").onclick = () => tourShow(TR.i - 1);
$("#tour-skip").onclick = tourEnd;
$("#help-btn").onclick = tourStart;
$("#rerun-tour").onclick = tourStart;
window.addEventListener("resize", () => {
  if ($("#tour").classList.contains("on")) tourPlace();
});
document.addEventListener("keydown", (e) => {
  if (!$("#tour").classList.contains("on")) return;
  if (e.key === "Escape") tourEnd();
  else if (e.key === "ArrowRight") $("#tour-next").click();
  else if (e.key === "ArrowLeft" && TR.i) tourShow(TR.i - 1);
});
const CL = { all: false, data: null };
const PHASE_LABEL = {
  PREFLIGHT: "Preflight",
  TAXI_OUT: "Taxi out",
  TAKEOFF: "Takeoff",
  CLIMB: "Climb",
  CRUISE: "Cruise",
  DESCENT: "Descent",
  APPROACH: "Approach",
  LANDED: "Landing",
  TAXI_IN: "Taxi in"
};
function loadChecklist() {
  return __async(this, null, function* () {
    try {
      const r = yield api("/api/checklist");
      CL.data = r;
      $("#cl-phase").textContent = PHASE_LABEL[r.phase] || r.phase;
      if (!r.checklist) {
        $("#cl-title").textContent = "No checklist for this aircraft yet";
        $("#cl-draft").style.display = "none";
        $("#cl-body").innerHTML = `<div class="card"><div class="empty">Built-in checklists are coming for the Sovereign, Praetor 600, Phenom 300 and Citation X. Press Edit to write your own.</div></div>`;
        return;
      }
      $("#cl-title").textContent = r.checklist.aircraft;
      $("#cl-draft").style.display = r.checklist.draft ? "" : "none";
      const lists = CL.all ? r.lists : r.lists.filter((l) => l.phase === r.phase);
      $("#cl-body").innerHTML = (lists.length ? lists : r.lists.slice(0, 1)).map((l) => `
      <div class="card cl-list ${l.complete ? "complete" : ""}"><h3>${esc(l.name)}${CL.all ? ` \xB7 ${esc(PHASE_LABEL[l.phase] || l.phase)}` : ""}${l.complete ? " \xB7 complete" : ""}</h3>
      ${l.items.map((it, j) => `<div class="cl-item ${it.done ? "done" : ""}" data-l="${l.index}" data-i="${j}">
        <span class="box">${it.done ? "\u2713" : ""}</span><span class="it">${esc(it.item)}</span><span class="st">${esc(it.state)}</span></div>`).join("")}</div>`).join("");
    } catch (e) {
    }
  });
}
$("#cl-body").addEventListener("click", (e) => __async(this, null, function* () {
  var _a;
  const row = e.target.closest(".cl-item");
  if (!row || !((_a = CL.data) == null ? void 0 : _a.checklist)) return;
  const done = !row.classList.contains("done");
  row.classList.toggle("done", done);
  row.querySelector(".box").textContent = done ? "\u2713" : "";
  yield api("/api/checklist/tick", { id: CL.data.checklist.id, list: +row.dataset.l, item: +row.dataset.i, done });
  loadChecklist();
}));
$("#cl-all").onclick = () => {
  CL.all = !CL.all;
  $("#cl-all").textContent = CL.all ? "Current phase only" : "Show all phases";
  loadChecklist();
};
$("#cl-reset").onclick = () => __async(this, null, function* () {
  yield api("/api/checklist/reset", {});
  loadChecklist();
});
$("#cl-edit").onclick = () => __async(this, null, function* () {
  var _a, _b;
  const id = (_b = (_a = CL.data) == null ? void 0 : _a.checklist) == null ? void 0 : _b.id;
  $("#cl-text").value = id ? (yield api(`/api/checklist/${encodeURIComponent(id)}/text`)).text : "## Before start | PREFLIGHT\nBattery - ON\nBeacon - ON\n\n## Before takeoff | TAXI_OUT\nFlaps - SET\n";
  $("#cl-editor").style.display = "";
  $("#cl-msg").textContent = "";
});
$("#cl-cancel").onclick = () => $("#cl-editor").style.display = "none";
$("#cl-import").onclick = () => __async(this, null, function* () {
  try {
    const r = yield api("/api/checklist/import", { code: $("#cl-code").value });
    $("#cl-msg").textContent = `Imported the ${r.aircraft} checklist.`;
    $("#cl-editor").style.display = "none";
    loadChecklist();
  } catch (e) {
    $("#cl-msg").textContent = e.message;
  }
});
$("#cl-share").onclick = () => __async(this, null, function* () {
  var _a, _b;
  const id = (_b = (_a = CL.data) == null ? void 0 : _a.checklist) == null ? void 0 : _b.id;
  if (!id) {
    $("#cl-msg").textContent = "Save your checklist first.";
    return;
  }
  try {
    const r = yield api(`/api/checklist/${encodeURIComponent(id)}/share`, {});
    $("#cl-msg").textContent = `Shared. Library code: ${r.code}`;
  } catch (e) {
    $("#cl-msg").textContent = e.message;
  }
});
$("#cl-save").onclick = () => __async(this, null, function* () {
  var _a, _b, _c, _d;
  const id = ((_b = (_a = CL.data) == null ? void 0 : _a.checklist) == null ? void 0 : _b.id) || "my_" + (S.ofp && S.ofp.aircraft.type || "aircraft").toLowerCase();
  try {
    yield api(`/api/checklist/${encodeURIComponent(id)}/text`, {
      text: $("#cl-text").value,
      aircraft: ((_d = (_c = CL.data) == null ? void 0 : _c.checklist) == null ? void 0 : _d.aircraft) || S.ofp && (S.ofp.aircraft.name || S.ofp.aircraft.type)
    });
    $("#cl-editor").style.display = "none";
    loadChecklist();
  } catch (e) {
    $("#cl-msg").textContent = e.message;
  }
});
$("#cl-revert").onclick = () => __async(this, null, function* () {
  var _a, _b;
  const id = (_b = (_a = CL.data) == null ? void 0 : _a.checklist) == null ? void 0 : _b.id;
  if (id) yield api(`/api/checklist/${encodeURIComponent(id)}/revert`, {});
  $("#cl-editor").style.display = "none";
  loadChecklist();
});
const LB = { sel: null, map: null, layer: null };
const gradeClass = (g) => (g || "F")[0];
const hm = (min) => min == null ? "-" : `${Math.floor(min / 60)}:${String(min % 60).padStart(2, "0")}`;
function loadLogbook() {
  return __async(this, null, function* () {
    try {
      const r = yield api("/api/logbook");
      $("#lb-rec").style.display = r.recording ? "" : "none";
      if (!r.flights.length) {
        $("#lb-list").innerHTML = `<div class="empty">Flights are logged automatically from takeoff to landing.</div>`;
        return;
      }
      $("#lb-list").innerHTML = `<table class="lb"><tr><th>Date</th><th>Route</th><th>Status</th><th>Aircraft</th><th>Time</th><th>Landing</th><th>Grade</th><th>VATSIM</th></tr>` + r.flights.map((f) => `<tr class="lbrow ${f.id === LB.sel ? "sel" : ""}" data-id="${esc(f.id)}">
        <td>${esc((f.takeoff_utc || "").slice(0, 10))}</td><td>${esc(f.dep || "?")} \u2192 ${esc(f.arr || "?")}</td><td>${statusPill(f.status)}</td>
        <td style="font-family:var(--sans)">${esc(f.aircraft || "")}</td><td>${hm(f.minutes)}</td>
        <td>${f.landing ? esc(f.landing.rate_fpm) + " fpm" : "-"}</td>
        <td>${f.landing ? `<span class="grade ${gradeClass(f.landing.grade)}">${esc(f.landing.grade)}</span>` : "-"}</td>
        <td>${f.vatsim ? "Yes" : "No"}</td></tr>`).join("") + "</table>";
      if (!LB.sel) showFlight(r.flights[0].id);
    } catch (e) {
    }
  });
}
$("#lb-list").addEventListener("click", (e) => {
  const tr = e.target.closest("tr[data-id]");
  if (tr) showFlight(tr.dataset.id);
});
$("#lb-delete").onclick = () => __async(this, null, function* () {
  if (!LB.sel) return;
  yield fetch("/api/logbook/" + encodeURIComponent(LB.sel), { method: "DELETE", headers: { "X-SkyBrief": "1" } });
  LB.sel = null;
  $("#lb-detail").style.display = "none";
  loadLogbook();
});
function lineChart(el, pts, color, events) {
  if (pts.length < 2) {
    el.innerHTML = `<div class="empty">Not enough data.</div>`;
    return;
  }
  const W = 600, H = 180, P = 50;
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y1 = Math.max(...ys) * 1.08 || 1;
  const X = (x) => P + (x - x0) / (x1 - x0 || 1) * (W - P - 6), Y = (y) => H - 18 - y / y1 * (H - 28);
  const path = pts.map((p, i) => `${i ? "L" : "M"}${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join("");
  const grid = [0, 0.5, 1].map((f) => `<line x1="${P}" x2="${W - 6}" y1="${Y(y1 * f / 1.08)}" y2="${Y(y1 * f / 1.08)}" stroke="#263241"/><text x="${P - 4}" y="${Y(y1 * f / 1.08) + 4}" fill="#8b98a7" font-size="10" text-anchor="end">${Math.round(y1 * f / 1.08).toLocaleString()}</text>`).join("");
  const marks = (events || []).filter((e) => e.t >= x0 && e.t <= x1).map((e) => `<line x1="${X(e.t)}" x2="${X(e.t)}" y1="8" y2="${H - 18}" stroke="${e.kind === "Warning" ? "#ff6b6b" : "#ff5ce6"}" stroke-dasharray="3 3"/>`).join("");
  const xt = [0, 0.5, 1].map((f) => {
    const t = x0 + (x1 - x0) * f;
    return `<text x="${X(t)}" y="${H - 4}" fill="#8b98a7" font-size="10" text-anchor="${f === 0 ? "start" : f === 1 ? "end" : "middle"}">${hm(Math.round(t / 60))}</text>`;
  }).join("");
  el.innerHTML = `<div class="chart"><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${grid}${marks}<path d="${path}" fill="none" stroke="${color}" stroke-width="2"/>${xt}</svg></div>`;
}
const STATUS_LABEL = { complete: ["ok", "Complete"], diverted: ["warn", "Diverted"], incomplete: ["bad", "Incomplete"] };
function statusPill(s) {
  const x = STATUS_LABEL[s || "complete"] || STATUS_LABEL.complete;
  return `<span class="pill ${x[0]}">${x[1]}</span>`;
}
function saveFlightInfo(body) {
  return __async(this, null, function* () {
    if (!LB.sel) return;
    try {
      yield api("/api/logbook/" + encodeURIComponent(LB.sel), body);
      $("#lb-status-msg").textContent = "Saved";
      setTimeout(() => $("#lb-status-msg").textContent = "", 2e3);
      loadLogbook();
    } catch (e) {
      $("#lb-status-msg").textContent = e.message;
    }
  });
}
$("#lb-status").onchange = () => saveFlightInfo({ status: $("#lb-status").value });
$("#lb-remarks-save").onclick = () => saveFlightInfo({ remarks: $("#lb-remarks").value });
function showFlight(id) {
  return __async(this, null, function* () {
    LB.sel = id;
    document.querySelectorAll("#lb-list tr[data-id]").forEach((tr2) => tr2.classList.toggle("sel", tr2.dataset.id === id));
    const f = yield api("/api/logbook/" + encodeURIComponent(id));
    $("#lb-detail").style.display = "";
    $("#lb-title").textContent = `${f.dep || "?"} \u2192 ${f.arr || "?"} \xB7 ${f.callsign || ""} \xB7 ${(f.takeoff_utc || "").replace("T", " ").slice(0, 16)}Z` + (f.planned_arr && f.arr && f.planned_arr !== f.arr ? ` (planned ${f.planned_arr})` : "");
    $("#lb-status").value = f.status || "complete";
    $("#lb-remarks").value = f.remarks || "";
    $("#lb-status-msg").textContent = "";
    const l = f.landing || {};
    $("#lb-landing").innerHTML = l.grade ? `
    <div class="row" style="align-items:center"><div class="bigg"><span class="grade ${gradeClass(l.grade)}" style="font-size:34px;padding:4px 14px">${esc(l.grade)}</span></div>
    <div style="flex:2">${stat("Touchdown rate", `${esc(l.rate_fpm)} fpm`)}${stat("Runway", esc(l.runway || "-"))}</div></div>
    ${stat("Past the threshold", l.tdz_ft != null ? `${fmt(l.tdz_ft)} ft` : "-")}
    ${stat("Off centerline", l.centerline_ft != null ? `${Math.abs(l.centerline_ft)} ft ${l.centerline_ft > 0 ? "right" : "left"}` : "-")}
    ${stat("Stable approach", l.stable == null ? "-" : l.stable ? "Yes" : "No")}
    ${stat("Flight time", hm(f.minutes))}${stat("Fuel used", f.fuel_used_lbs != null ? fmt(f.fuel_used_lbs) + " lbs" : "-")}
    ${stat("ATC tuned", esc((f.atc || []).join(", ") || "-"))}` : `<div class="empty">No landing recorded.</div>`;
    $("#lb-events").innerHTML = (f.events || []).map((e) => `<div class="ev ${esc(e.kind)}"><span class="t">${hm(Math.round(e.t / 60))}</span><span>${esc(e.kind)}${e.note ? " \xB7 " + esc(e.note) : ""}</span></div>`).join("");
    const tr = f.track || [];
    lineChart($("#lb-alt"), tr.map((p) => [p[0], p[3]]), "#3ee07f", f.events);
    lineChart($("#lb-spd"), tr.map((p) => [p[0], p[4]]), "#5cd0f0", f.events);
    if (!LB.map) {
      LB.map = L.map("lb-map", { zoomControl: true, attributionControl: false });
      L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}", { attribution: "\xA9 Esri", maxZoom: 16 }).addTo(LB.map);
      LB.layer = L.layerGroup().addTo(LB.map);
      api("/api/sectors").then((g) => L.geoJSON(g, { interactive: false, style: { color: "#2a3644", weight: 1, fill: false } }).addTo(LB.map)).catch(() => {
      });
    }
    LB.layer.clearLayers();
    setTimeout(() => {
      LB.map.invalidateSize();
      if (tr.length > 1) {
        const line = L.polyline(tr.map((p) => [p[1], p[2]]), { color: "#ff5ce6", weight: 3 }).addTo(LB.layer);
        (f.events || []).filter((e) => e.lat != null).forEach((e) => L.circleMarker([e.lat, e.lon], { radius: 5, color: e.kind === "Warning" ? "#ff6b6b" : "#3ee07f", fillOpacity: 1 }).bindTooltip(`${e.kind}${e.note ? ": " + e.note : ""}`, { className: "lbl" }).addTo(LB.layer));
        LB.map.fitBounds(line.getBounds(), { padding: [20, 20] });
      }
    }, 50);
  });
}
function nextWaypoint(lat, lon) {
  var _a;
  const pts = ((_a = S.ofp) == null ? void 0 : _a.route_points) || [];
  if (pts.length < 2) return "";
  let best = 0, bd = Infinity;
  pts.forEach((p, i) => {
    const d = (p.lat - lat) ** 2 + ((p.lon - lon) * Math.cos(lat * Math.PI / 180)) ** 2;
    if (d < bd) {
      bd = d;
      best = i;
    }
  });
  const a = pts[best], b = pts[Math.min(best + 1, pts.length - 1)];
  const ahead = (b.lat - a.lat) * (lat - a.lat) + (b.lon - a.lon) * (lon - a.lon) > 0;
  return (ahead ? b : a).ident;
}
function pollSim() {
  return __async(this, null, function* () {
    try {
      S.sim = yield api("/api/sim");
      const p = $("#p-sim");
      p.className = "pill " + (S.sim.connected ? "ok" : "warn");
      p.textContent = S.sim.connected ? "Sim connected" : "Sim not connected";
      p.title = S.sim.error || "";
      const d = S.sim.data || {};
      if (S.sim.connected && d.lat != null) {
        $("#b-alt").textContent = `${fmt(Math.round(d.alt))} / ${Math.round(d.gs || 0)}`;
        $("#b-next").textContent = nextWaypoint(d.lat, d.lon) || "-----";
        if (M.map) {
          M.me.setLatLng([d.lat, d.lon]).setIcon(planeIcon(d.hdg, "#3ee07f", 34));
          if (!M.map.hasLayer(M.me)) M.me.addTo(M.map);
          if ($("#l-follow").checked) M.map.panTo([d.lat, d.lon], { animate: true });
        }
      }
    } catch (e) {
    }
  });
}
setInterval(() => {
  const n = /* @__PURE__ */ new Date();
  $("#b-utc").textContent = n.toISOString().slice(11, 16) + "Z";
}, 1e3);
(function start() {
  return __async(this, null, function* () {
    const mode = new URLSearchParams(location.search).get("mode");
    const insim = mode === "panel" || mode === "efb";
    if (insim) document.body.classList.add("insim", mode);
    yield loadSettings().catch(() => {
    });
    yield loadOFP(false);
    loadInbox();
    pollSim();
    loadVatsim();
    setInterval(loadVatsim, 3e4);
    setInterval(loadInbox, 8e3);
    loadRadio();
    setInterval(() => {
      if ($("#view-acars").classList.contains("active")) loadRadio();
    }, 3e3);
    setInterval(pollSim, 1e3);
    pollCopilot();
    setInterval(pollCopilot, 2e3);
    setInterval(() => {
      if ($("#view-checklist").classList.contains("active") && $("#cl-editor").style.display === "none") loadChecklist();
    }, 4e3);
    loadCopilotOptions();
    loadAccount();
    setInterval(loadAccount, 3e4);
    loadAIOptions();
    msfsStatus("#ms-status");
    if (window.SB_READY) window.SB_READY();
    try {
      $("#ver").textContent = "SkyBrief " + (yield api("/api/account")).version;
    } catch (e) {
    }
    if (!insim && !S.settings.setup_done && !S.settings.demo) {
      $("#wizard").style.display = "flex";
      wzShow(0);
    } else if (!insim && !S.settings.tour_done) setTimeout(tourStart, 600);
    pollAI();
    setInterval(pollAI, 3e3);
    const h = location.hash.slice(1);
    if (insim) showTab("brief");
    else if (h) showTab(h);
  });
})();
