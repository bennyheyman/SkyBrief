/* SkyBrief compatibility layer for the MSFS EFB and toolbar (Coherent GT, an older browser engine).
 * Loaded before everything else. It only fills in what's missing, so normal browsers are unaffected,
 * and it reports any startup error on screen (and to the EFB app) instead of leaving a blank page.
 * Written in plain ES5 on purpose. */
(function () {
  "use strict";
  var w = window;

  /* ---- show errors instead of a blank screen ---- */
  var shown = 0;
  function report(msg) {
    try {
      if (w.parent && w.parent !== w) w.parent.postMessage({ skybrief: "error", message: String(msg) }, "*");
    } catch (e) { /* ignore */ }
    try {
      var x = new XMLHttpRequest();
      x.open("POST", "/api/client-error", true);
      x.setRequestHeader("Content-Type", "application/json");
      x.setRequestHeader("X-SkyBrief", "1");
      x.send(JSON.stringify({ message: String(msg), agent: navigator.userAgent, url: location.href }));
    } catch (e) { /* ignore */ }
    if (shown++ > 3 || !document.body) return;
    var d = document.getElementById("sb-error") || document.createElement("div");
    d.id = "sb-error";
    d.setAttribute("style", "position:fixed;left:8px;right:8px;bottom:8px;z-index:99999;background:#3a1215;color:#ffd7d7;" +
      "border:1px solid #ff6b6b;border-radius:8px;padding:8px 12px;font:13px monospace;white-space:pre-wrap");
    d.textContent = (d.textContent ? d.textContent + "\n" : "SkyBrief hit a problem (please send this to #help on Discord):\n") + msg;
    document.body.appendChild(d);
  }
  w.SB_REPORT = report;
  w.addEventListener("error", function (e) {
    report((e.message || "Error") + (e.filename ? " @ " + e.filename.split("/").pop() + ":" + e.lineno + ":" + e.colno : ""));
  });
  w.addEventListener("unhandledrejection", function (e) {
    var r = e && e.reason;
    if (r && r.name === "AbortError") return;
    // Network hiccups are handled by the app; only report real crashes.
    if (r && /^(Failed to fetch|Network|HTTP \d)/.test(String(r.message || r))) return;
    report("Unhandled: " + (r && (r.stack || r.message) || r));
  });

  /* ---- small built-ins older engines lack ---- */
  function def(obj, name, fn) { if (obj && !obj[name]) try { Object.defineProperty(obj, name, { value: fn, writable: true, configurable: true }); } catch (e) { obj[name] = fn; } }
  def(Object, "entries", function (o) { return Object.keys(o).map(function (k) { return [k, o[k]]; }); });
  def(Object, "values", function (o) { return Object.keys(o).map(function (k) { return o[k]; }); });
  def(Object, "assign", function (t) {
    for (var i = 1; i < arguments.length; i++) { var s = arguments[i]; if (s) for (var k in s) if (Object.prototype.hasOwnProperty.call(s, k)) t[k] = s[k]; }
    return t;
  });
  def(Object, "fromEntries", function (it) { var o = {}; Array.prototype.forEach.call(it, function (p) { o[p[0]] = p[1]; }); return o; });
  def(Array.prototype, "includes", function (v) { return this.indexOf(v) !== -1 || (v !== v && this.some(function (x) { return x !== x; })); });
  def(Array.prototype, "find", function (f, t) { for (var i = 0; i < this.length; i++) if (f.call(t, this[i], i, this)) return this[i]; });
  def(Array.prototype, "findIndex", function (f, t) { for (var i = 0; i < this.length; i++) if (f.call(t, this[i], i, this)) return i; return -1; });
  def(Array.prototype, "flat", function () { return [].concat.apply([], this); });
  def(Array.prototype, "flatMap", function (f, t) { return [].concat.apply([], this.map(f, t)); });
  def(Array, "from", function (a, f) { var r = Array.prototype.slice.call(a); return f ? r.map(f) : r; });
  def(String.prototype, "includes", function (s, p) { return this.indexOf(s, p || 0) !== -1; });
  def(String.prototype, "startsWith", function (s, p) { p = p || 0; return this.substr(p, s.length) === s; });
  def(String.prototype, "endsWith", function (s) { return this.slice(-s.length) === s; });
  def(String.prototype, "padStart", function (n, c) { var s = String(this); c = c === undefined ? " " : String(c); while (s.length < n) s = c + s; return s.slice(-Math.max(n, String(this).length)); });
  def(String.prototype, "padEnd", function (n, c) { var s = String(this); c = c === undefined ? " " : String(c); while (s.length < n) s += c; return s.slice(0, Math.max(n, String(this).length)); });
  def(String.prototype, "repeat", function (n) { return new Array(n + 1).join(this); });
  def(String.prototype, "trimStart", function () { return String(this).replace(/^\s+/, ""); });
  def(String.prototype, "trimEnd", function () { return String(this).replace(/\s+$/, ""); });
  def(String.prototype, "replaceAll", function (a, b) { return String(this).split(a).join(b); });
  def(Number, "isFinite", function (v) { return typeof v === "number" && isFinite(v); });
  def(Number, "isInteger", function (v) { return typeof v === "number" && isFinite(v) && Math.floor(v) === v; });
  def(Number, "isNaN", function (v) { return v !== v; });
  if (w.NodeList) def(NodeList.prototype, "forEach", Array.prototype.forEach);
  if (w.Element) {
    def(Element.prototype, "matches", Element.prototype.webkitMatchesSelector || Element.prototype.msMatchesSelector);
    def(Element.prototype, "closest", function (sel) { var el = this; while (el && el.nodeType === 1) { if (el.matches(sel)) return el; el = el.parentNode; } return null; });
    def(Element.prototype, "remove", function () { if (this.parentNode) this.parentNode.removeChild(this); });
    def(Element.prototype, "prepend", function (n) { this.insertBefore(typeof n === "string" ? document.createTextNode(n) : n, this.firstChild); });
    def(Element.prototype, "append", function (n) { this.appendChild(typeof n === "string" ? document.createTextNode(n) : n); });
    def(Element.prototype, "toggleAttribute", function (n, f) { var on = f === undefined ? !this.hasAttribute(n) : f; if (on) this.setAttribute(n, ""); else this.removeAttribute(n); return on; });
    def(Element.prototype, "scrollTo", function (x, y) { if (typeof x === "object") { y = x.top; x = x.left; } if (x != null) this.scrollLeft = x; if (y != null) this.scrollTop = y; });
  }
  // classList.toggle(name, force) is broken in some old engines.
  try {
    var t = document.createElement("i");
    t.classList.toggle("a", false);
    if (t.classList.contains("a") && w.DOMTokenList) {
      var orig = DOMTokenList.prototype.toggle;
      DOMTokenList.prototype.toggle = function (n, f) { if (f === undefined) return orig.call(this, n); if (f) this.add(n); else this.remove(n); return !!f; };
    }
  } catch (e) { /* ignore */ }
  if (!w.requestAnimationFrame) w.requestAnimationFrame = function (f) { return setTimeout(function () { f(Date.now()); }, 16); };
  if (!w.CSS) w.CSS = {};
  if (!w.CSS.escape) w.CSS.escape = function (s) { return String(s).replace(/[^a-zA-Z0-9_-]/g, function (c) { return "\\" + c; }); };

  /* ---- URLSearchParams (just what SkyBrief uses) ---- */
  if (!w.URLSearchParams) {
    w.URLSearchParams = function (q) {
      var m = {};
      String(q || "").replace(/^\?/, "").split("&").forEach(function (p) {
        if (!p) return;
        var i = p.indexOf("="), k = decodeURIComponent((i < 0 ? p : p.slice(0, i)).replace(/\+/g, " "));
        m[k] = i < 0 ? "" : decodeURIComponent(p.slice(i + 1).replace(/\+/g, " "));
      });
      this.get = function (k) { return Object.prototype.hasOwnProperty.call(m, k) ? m[k] : null; };
      this.has = function (k) { return Object.prototype.hasOwnProperty.call(m, k); };
      this.set = function (k, v) { m[k] = String(v); };
      this.toString = function () { return Object.keys(m).map(function (k) { return encodeURIComponent(k) + "=" + encodeURIComponent(m[k]); }).join("&"); };
    };
  }

  /* ---- fetch, on top of XMLHttpRequest ---- */
  if (!w.fetch) {
    w.fetch = function (url, opts) {
      opts = opts || {};
      return new Promise(function (resolve, reject) {
        var x = new XMLHttpRequest();
        x.open(opts.method || "GET", url, true);
        var h = opts.headers || {};
        Object.keys(h).forEach(function (k) { x.setRequestHeader(k, h[k]); });
        x.onload = function () {
          var body = x.responseText;
          resolve({
            ok: x.status >= 200 && x.status < 300, status: x.status, statusText: x.statusText, url: url,
            headers: { get: function (n) { return x.getResponseHeader(n); } },
            text: function () { return Promise.resolve(body); },
            json: function () { try { return Promise.resolve(JSON.parse(body)); } catch (e) { return Promise.reject(e); } },
          });
        };
        x.onerror = function () { reject(new TypeError("Failed to fetch")); };
        x.ontimeout = x.onerror;
        if (opts.signal) opts.signal.onabort = function () { x.abort(); var e = new Error("Aborted"); e.name = "AbortError"; reject(e); };
        x.send(opts.body === undefined ? null : opts.body);
      });
    };
  }
  if (!w.AbortController) {
    w.AbortController = function () { var s = { aborted: false, onabort: null }; this.signal = s; this.abort = function () { s.aborted = true; if (s.onabort) s.onabort(); }; };
  }

  /* ---- tell the EFB app the page started (so it can show errors if it didn't) ---- */
  w.SB_READY = function () {
    try { if (w.parent && w.parent !== w) w.parent.postMessage({ skybrief: "ready" }, "*"); } catch (e) { /* ignore */ }
  };
})();
