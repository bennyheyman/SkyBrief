import { discordInteraction } from "./discord.js";
// SkyBrief cloud API (free): optional accounts, logbook sync, leaderboard, checklist library,
// bug reports and the update feed. AI features run on each pilot's own keys, not through here.
// The website in ../public is served by the same Worker.

const DAY = 86400;
const now = () => Math.floor(Date.now() / 1000);
const enc = new TextEncoder();

// ---------- helpers -------------------------------------------------------------------------
function json(data, status = 200, headers = {}) {
  return new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json", ...headers } });
}
const fail = (msg, status = 400) => json({ error: msg }, status);
const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
const b64url = (buf) => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const randomToken = (n = 32) => b64url(crypto.getRandomValues(new Uint8Array(n)));
const sha256 = async (s) => hex(await crypto.subtle.digest("SHA-256", enc.encode(s)));
const month = () => new Date().toISOString().slice(0, 7);

async function hmacHex(secret, data) {
  const key = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", key, enc.encode(data)));
}
function safeEqual(a, b) {
  if (a.length !== b.length) return false;
  let r = 0;
  for (let i = 0; i < a.length; i++) r |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return r === 0;
}

async function hashPassword(password, saltHex) {
  const salt = saltHex ? Uint8Array.from(saltHex.match(/../g).map((h) => parseInt(h, 16))) : crypto.getRandomValues(new Uint8Array(16));
  const key = await crypto.subtle.importKey("raw", enc.encode(password), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt, iterations: 100000 }, key, 256);
  return { hash: hex(bits), salt: hex(salt) };
}

async function rateLimit(env, key, max, windowSec) {
  const t = now();
  await env.DB.prepare("DELETE FROM attempts WHERE ts < ?").bind(t - windowSec).run();
  const row = await env.DB.prepare("SELECT COUNT(*) AS n FROM attempts WHERE k = ? AND ts >= ?").bind(key, t - windowSec).first();
  if (row.n >= max) return false;
  await env.DB.prepare("INSERT INTO attempts (k, ts) VALUES (?, ?)").bind(key, t).run();
  return true;
}
// The request body as an object, whatever was sent (bad JSON, null, a list...).
async function readBody(req) {
  try {
    const b = await req.json();
    return b && typeof b === "object" && !Array.isArray(b) ? b : {};
  } catch {
    return {};
  }
}
const str = (v) => (typeof v === "string" ? v : "");
const ip = (req) => req.headers.get("cf-connecting-ip") || "local";

// ---------- sessions ----------------------------------------------------------------------------
async function createSession(env, userId, kind) {
  const token = randomToken();
  await env.DB.prepare("INSERT INTO sessions (token_hash, user_id, kind, created, expires) VALUES (?, ?, ?, ?, ?)")
    .bind(await sha256(token), userId, kind, now(), now() + 90 * DAY).run();
  return token;
}
function sessionCookie(token, env) {
  const secure = env.SITE_URL.startsWith("https") ? " Secure;" : "";
  return `sb_session=${token}; Path=/; HttpOnly;${secure} SameSite=Lax; Max-Age=${90 * DAY}`;
}
async function currentUser(req, env) {
  let token = (req.headers.get("authorization") || "").replace(/^Bearer\s+/i, "");
  if (!token) {
    const m = (req.headers.get("cookie") || "").match(/(?:^|;\s*)sb_session=([^;]+)/);
    token = m ? m[1] : "";
  }
  if (!token) return null;
  const row = await env.DB.prepare(
    "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ? AND s.expires > ?"
  ).bind(await sha256(token), now()).first();
  return row || null;
}
async function needUser(req, env) {
  const u = await currentUser(req, env);
  if (!u) throw fail("Sign in first.", 401);
  return u;
}

// ---------- accounts --------------------------------------------------------------------------
async function register(req, env) {
  if (!(await rateLimit(env, "reg:" + ip(req), 10, 3600))) return fail("Too many tries. Wait a bit.", 429);
  const { email, password } = await readBody(req);
  const e = String(email || "").trim().toLowerCase();
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(e)) return fail("Enter a valid email.");
  if (typeof password !== "string" || password.length < 8) return fail("Use at least 8 characters for your password.");
  if (password.length > 256) return fail("That password is too long (256 characters at most).");
  if (await env.DB.prepare("SELECT 1 FROM users WHERE email = ?").bind(e).first()) return fail("That email already has an account. Sign in instead.");
  const { hash, salt } = await hashPassword(password);
  const id = crypto.randomUUID();
  await env.DB.prepare("INSERT INTO users (id, email, pw_hash, pw_salt, created) VALUES (?, ?, ?, ?, ?)").bind(id, e, hash, salt, now()).run();
  const token = await createSession(env, id, "web");
  return json({ ok: true, token }, 200, { "set-cookie": sessionCookie(token, env) });
}

async function login(req, env) {
  if (!(await rateLimit(env, "login:" + ip(req), 20, 900))) return fail("Too many tries. Wait 15 minutes.", 429);
  const { email, password, app } = await readBody(req);
  const u = await env.DB.prepare("SELECT * FROM users WHERE email = ?").bind(String(email || "").trim().toLowerCase()).first();
  if (!u || !u.pw_hash) return fail("Wrong email or password.", 401);
  const { hash } = await hashPassword(String(password || ""), u.pw_salt);
  if (!safeEqual(hash, u.pw_hash)) return fail("Wrong email or password.", 401);
  const token = await createSession(env, u.id, app ? "app" : "web");
  return json({ ok: true, token }, 200, app ? {} : { "set-cookie": sessionCookie(token, env) });
}

async function logout(req, env) {
  const m = (req.headers.get("cookie") || "").match(/sb_session=([^;]+)/);
  const token = (req.headers.get("authorization") || "").replace(/^Bearer\s+/i, "") || (m && m[1]);
  if (token) await env.DB.prepare("DELETE FROM sessions WHERE token_hash = ?").bind(await sha256(token)).run();
  return json({ ok: true }, 200, { "set-cookie": "sb_session=; Path=/; Max-Age=0" });
}

// Google sign-in (OAuth code flow). ?link=CODE also signs the desktop app in.
async function googleStart(req, env) {
  const url = new URL(req.url);
  if (!env.GOOGLE_CLIENT_ID || !env.GOOGLE_CLIENT_SECRET)
    return new Response("Google sign-in isn't switched on yet. Please sign up with your email and a password instead.",
      { status: 503, headers: { "content-type": "text/plain; charset=utf-8" } });
  const state = randomToken(16) + "." + (url.searchParams.get("link") || "");
  const p = new URLSearchParams({
    client_id: env.GOOGLE_CLIENT_ID, redirect_uri: env.SITE_URL + "/auth/google/callback", response_type: "code",
    scope: "openid email profile", state, prompt: "select_account",
  });
  return new Response(null, { status: 302, headers: {
    location: "https://accounts.google.com/o/oauth2/v2/auth?" + p,
    "set-cookie": `sb_oauth=${state}; Path=/auth; HttpOnly; Secure; SameSite=Lax; Max-Age=600`,
  } });
}

async function googleCallback(req, env) {
  const url = new URL(req.url);
  const state = url.searchParams.get("state") || "";
  const cookie = ((req.headers.get("cookie") || "").match(/sb_oauth=([^;]+)/) || [])[1];
  if (!cookie || cookie !== state) return new Response("Sign-in expired. Please try again.", { status: 400 });
  const r = await fetch("https://oauth2.googleapis.com/token", {
    method: "POST", headers: { "content-type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ code: url.searchParams.get("code") || "", client_id: env.GOOGLE_CLIENT_ID,
      client_secret: env.GOOGLE_CLIENT_SECRET, redirect_uri: env.SITE_URL + "/auth/google/callback", grant_type: "authorization_code" }),
  });
  const tok = await r.json();
  if (!tok.id_token) return new Response("Google sign-in failed.", { status: 400 });
  const claims = JSON.parse(atob(tok.id_token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
  if (!claims.email_verified) return new Response("Your Google email isn't verified.", { status: 400 });
  const email = claims.email.toLowerCase();
  let u = await env.DB.prepare("SELECT * FROM users WHERE google_sub = ? OR email = ?").bind(claims.sub, email).first();
  if (!u) {
    u = { id: crypto.randomUUID() };
    await env.DB.prepare("INSERT INTO users (id, email, google_sub, created) VALUES (?, ?, ?, ?)").bind(u.id, email, claims.sub, now()).run();
  } else if (!u.google_sub) {
    await env.DB.prepare("UPDATE users SET google_sub = ? WHERE id = ?").bind(claims.sub, u.id).run();
  }
  const token = await createSession(env, u.id, "web");
  const link = state.split(".")[1];
  if (link) await approveLinkFor(env, link, u.id);
  return new Response(null, { status: 302, headers: { location: link ? "/account.html?linked=1" : "/account.html", "set-cookie": sessionCookie(token, env) } });
}

// Desktop sign-in: the app gets a code, opens the website, and polls until you approve.
async function linkStart(req, env) {
  const code = randomToken(9);
  await env.DB.prepare("INSERT INTO links (code, created) VALUES (?, ?)").bind(code, now()).run();
  return json({ code, url: `${env.SITE_URL}/login.html?link=${code}` });
}
async function approveLinkFor(env, code, userId) {
  const row = await env.DB.prepare("SELECT * FROM links WHERE code = ? AND created > ?").bind(code, now() - 900).first();
  if (!row) return false;
  const token = await createSession(env, userId, "app");
  await env.DB.prepare("UPDATE links SET token = ? WHERE code = ?").bind(token, code).run();
  return true;
}
async function linkApprove(req, env) {
  const u = await needUser(req, env);
  const { code } = await readBody(req);
  return (await approveLinkFor(env, code, u.id)) ? json({ ok: true }) : fail("That sign-in link expired. Start again from the app.");
}
async function linkPoll(req, env) {
  const code = new URL(req.url).searchParams.get("code");
  const row = await env.DB.prepare("SELECT * FROM links WHERE code = ?").bind(code).first();
  if (!row) return fail("Unknown code", 404);
  if (!row.token) return json({ pending: true });
  await env.DB.prepare("DELETE FROM links WHERE code = ?").bind(code).run();
  return json({ token: row.token });
}

// ---------- account page ---------------------------------------------------------------------------
async function me(req, env) {
  const u = await needUser(req, env);
  return json({ email: u.email, public_name: u.public_name, google: !!u.google_sub });
}

async function setPublicName(req, env) {
  const u = await needUser(req, env);
  const { name } = await readBody(req);
  const n = String(name || "").trim().slice(0, 24);
  if (n && !/^[\w .-]+$/.test(n)) return fail("Use letters, numbers, spaces, dots, dashes or underscores.");
  await env.DB.prepare("UPDATE users SET public_name = ? WHERE id = ?").bind(n || null, u.id).run();
  return json({ ok: true });
}

async function deleteAccount(req, env) {
  const u = await needUser(req, env);
  for (const t of ["sessions", "flights", "checklists"]) await env.DB.prepare(`DELETE FROM ${t} WHERE user_id = ?`).bind(u.id).run();
  await env.DB.prepare("DELETE FROM users WHERE id = ?").bind(u.id).run();
  return json({ ok: true }, 200, { "set-cookie": "sb_session=; Path=/; Max-Age=0" });
}

// ---------- logbook, leaderboard, checklists ------------------------------------------------------------
async function logbookPut(req, env) {
  const u = await needUser(req, env);
  const f = await readBody(req);
  if (!f.id) return fail("Missing flight id");
  const track = JSON.stringify(f.track || []).slice(0, 900_000);
  const l = f.landing || {};
  const summary = { ...f, track: undefined };
  await env.DB.prepare("INSERT INTO flights (user_id, id, takeoff_utc, dep, arr, aircraft, grade, score, rate_fpm, summary, track, created) " +
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(user_id, id) DO UPDATE SET summary = excluded.summary, track = excluded.track")
    .bind(u.id, String(f.id).slice(0, 64), f.takeoff_utc || null, f.dep || null, f.arr || null, String(f.aircraft || "").slice(0, 80),
      l.grade || null, l.score ?? null, l.rate_fpm ?? null, JSON.stringify(summary), track, now()).run();
  return json({ ok: true });
}
async function logbookList(req, env) {
  const u = await needUser(req, env);
  const rows = (await env.DB.prepare("SELECT id, takeoff_utc, dep, arr, aircraft, grade, score, rate_fpm FROM flights WHERE user_id = ? ORDER BY takeoff_utc DESC LIMIT 500").bind(u.id).all()).results;
  return json({ flights: rows });
}
async function logbookGet(req, env, id) {
  const u = await needUser(req, env);
  const row = await env.DB.prepare("SELECT summary, track FROM flights WHERE user_id = ? AND id = ?").bind(u.id, id).first();
  if (!row) return fail("Not found", 404);
  return json({ ...JSON.parse(row.summary), track: JSON.parse(row.track || "[]") });
}

async function leaderboard(req, env) {
  const period = new URL(req.url).searchParams.get("period") || "month";
  const since = period === "all" ? "0000" : new Date(Date.now() - 31 * DAY * 1000).toISOString();
  const rows = (await env.DB.prepare(
    "SELECT u.public_name AS pilot, f.aircraft, f.arr, f.grade, f.score, f.rate_fpm, f.takeoff_utc FROM flights f " +
    "JOIN users u ON u.id = f.user_id WHERE u.public_name IS NOT NULL AND f.score IS NOT NULL AND f.takeoff_utc >= ? " +
    "ORDER BY f.score DESC, ABS(f.rate_fpm) ASC LIMIT 50").bind(since).all()).results;
  return json({ period, rows }, 200, { "cache-control": "public, max-age=120" });
}

async function checklistList(req, env) {
  const q = (new URL(req.url).searchParams.get("q") || "").toLowerCase();
  const rows = (await env.DB.prepare(
    "SELECT c.id, c.aircraft, c.downloads, c.updated, u.public_name AS author FROM checklists c JOIN users u ON u.id = c.user_id " +
    "WHERE LOWER(c.aircraft) LIKE ? ORDER BY c.downloads DESC LIMIT 100").bind(`%${q}%`).all()).results;
  return json({ checklists: rows });
}
async function checklistGet(req, env, id) {
  const row = await env.DB.prepare("SELECT id, aircraft, match, lists FROM checklists WHERE id = ?").bind(id).first();
  if (!row) return fail("Not found", 404);
  await env.DB.prepare("UPDATE checklists SET downloads = downloads + 1 WHERE id = ?").bind(id).run();
  return json({ id: row.id, aircraft: row.aircraft, match: JSON.parse(row.match || "[]"), lists: JSON.parse(row.lists) });
}
async function checklistPublish(req, env) {
  const u = await needUser(req, env);
  if (!u.public_name) return fail("Set a public pilot name on your account page first.");
  const { aircraft, match, lists } = await readBody(req);
  if (!aircraft || !Array.isArray(lists) || !lists.length) return fail("A checklist needs an aircraft name and at least one list.");
  const body = JSON.stringify(lists);
  if (body.length > 60_000) return fail("That checklist is too long.");
  const id = crypto.randomUUID().slice(0, 12);
  await env.DB.prepare("INSERT INTO checklists (id, user_id, aircraft, match, lists, created, updated) VALUES (?, ?, ?, ?, ?, ?, ?)")
    .bind(id, u.id, String(aircraft).slice(0, 80), JSON.stringify(match || []), body, now(), now()).run();
  return json({ ok: true, id });
}

// ---------- bug reports and updates ------------------------------------------------------------------------
async function bugReport(req, env) {
  if (!(await rateLimit(env, "bug:" + ip(req), 10, 3600))) return fail("Too many reports. Try again later.", 429);
  const u = await currentUser(req, env);
  const { text, version, log } = await readBody(req);
  if (!text || String(text).length < 5) return fail("Tell us what went wrong.");
  const res = await env.DB.prepare("INSERT INTO bugs (created, version, text, log, user_id, ip) VALUES (?, ?, ?, ?, ?, ?)")
    .bind(now(), String(version || "").slice(0, 20), String(text).slice(0, 4000), String(log || "").slice(0, 20000), u ? u.id : null, ip(req)).run();
  if (env.DISCORD_BUG_WEBHOOK) {
    await fetch(env.DISCORD_BUG_WEBHOOK, { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ content: `**Bug #${res.meta.last_row_id}** (v${version || "?"})\n${String(text).slice(0, 1500)}` }) }).catch(() => {});
  }
  return json({ ok: true, id: res.meta.last_row_id });
}
const update = (req, env) => json({ version: env.LATEST_VERSION, url: env.LATEST_URL, sha256: env.LATEST_SHA256,
  installer_url: env.LATEST_INSTALLER_URL, installer_sha256: env.LATEST_INSTALLER_SHA256, notes: env.LATEST_NOTES });

// ---------- router ----------------------------------------------------------------------------------------
const ROUTES = [
  ["POST", "/api/auth/register", register], ["POST", "/api/auth/login", login], ["POST", "/api/auth/logout", logout],
  ["GET", "/auth/google", googleStart], ["GET", "/auth/google/callback", googleCallback],
  ["POST", "/api/link/start", linkStart], ["POST", "/api/link/approve", linkApprove], ["GET", "/api/link/poll", linkPoll],
  ["GET", "/api/me", me], ["POST", "/api/me/name", setPublicName], ["POST", "/api/me/delete", deleteAccount],
  ["POST", "/api/logbook", logbookPut], ["GET", "/api/logbook", logbookList], ["GET", /^\/api\/logbook\/([\w-]+)$/, logbookGet],
  ["GET", "/api/leaderboard", leaderboard],
  ["GET", "/api/checklists", checklistList], ["GET", /^\/api\/checklists\/([\w-]+)$/, checklistGet], ["POST", "/api/checklists", checklistPublish],
  ["POST", "/api/bugs", bugReport], ["GET", "/api/update", update],
];

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    if (req.method === "POST" && url.pathname === "/discord/interactions") {
      try {
        return await discordInteraction(req, env, ctx, rateLimit);
      } catch (e) {
        console.error(e);
        return new Response("Error", { status: 500 });
      }
    }
    for (const [method, path, fn] of ROUTES) {
      if (req.method !== method) continue;
      const m = typeof path === "string" ? (url.pathname === path ? [] : null) : url.pathname.match(path);
      if (!m) continue;
      try {
        return await fn(req, env, ...m.slice(1));
      } catch (e) {
        if (e instanceof Response) return e;
        console.error(e);
        return fail("Something went wrong on our side.", 500);
      }
    }
    if (url.pathname.startsWith("/api/")) return fail("Not found", 404);
    return env.ASSETS.fetch(req);
  },
};
