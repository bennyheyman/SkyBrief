// Shared bits for every page: nav, footer, API helper.
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
async function api(path, body, method) {
  const r = await fetch(path, { method: method || (body ? "POST" : "GET"), credentials: "same-origin",
    headers: body ? { "content-type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(j.error || `Error ${r.status}`), { status: r.status });
  return j;
}
document.addEventListener("DOMContentLoaded", () => {
  const nav = document.createElement("header");
  nav.className = "nav";
  nav.innerHTML = `<div class="wrap"><a class="logo" href="/">SKY<span>BRIEF</span></a>
    <nav><a href="/#features">Features</a><a href="/#pricing">Free</a><a href="/setup.html">Setup &amp; FAQ</a>
    <a href="/leaderboard.html">Leaderboard</a><a href="/checklists.html">Checklists</a></nav>
    <a class="btn" href="/account.html" id="nav-account">Account</a></div>`;
  document.body.prepend(nav);
  const foot = document.createElement("footer");
  foot.innerHTML = `<div class="wrap"><span>© SkyBrief</span><a href="/setup.html#faq">Help</a><a href="/privacy.html">Privacy</a>
    <a href="/terms.html">Terms</a><a href="mailto:support@skybrief.app">support@skybrief.app</a><a href="#" id="discord-link">Discord</a>
    <span style="flex:1"></span><span>Not affiliated with Microsoft, VATSIM, Navigraph, SimBrief or iniBuilds.</span></div>`;
  document.body.append(foot);
});
