-- SkyBrief cloud database (Cloudflare D1)
CREATE TABLE IF NOT EXISTS users (
  id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, pw_hash TEXT, pw_salt TEXT, google_sub TEXT,
  public_name TEXT, created INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL, kind TEXT NOT NULL, created INTEGER NOT NULL, expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS links (
  code TEXT PRIMARY KEY, token TEXT, created INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS flights (
  user_id TEXT NOT NULL, id TEXT NOT NULL, takeoff_utc TEXT, dep TEXT, arr TEXT, aircraft TEXT, grade TEXT,
  score INTEGER, rate_fpm INTEGER, summary TEXT, track TEXT, created INTEGER NOT NULL, PRIMARY KEY (user_id, id)
);
CREATE INDEX IF NOT EXISTS flights_score ON flights (score DESC, created DESC);
CREATE TABLE IF NOT EXISTS checklists (
  id TEXT PRIMARY KEY, user_id TEXT NOT NULL, aircraft TEXT NOT NULL, match TEXT, lists TEXT NOT NULL,
  downloads INTEGER NOT NULL DEFAULT 0, created INTEGER NOT NULL, updated INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS bugs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, created INTEGER NOT NULL, version TEXT, text TEXT, log TEXT, user_id TEXT, ip TEXT
);
CREATE TABLE IF NOT EXISTS attempts (k TEXT NOT NULL, ts INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS attempts_k ON attempts (k, ts);
