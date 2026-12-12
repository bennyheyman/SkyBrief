"""Website and accounts stress test: 90 full account lifecycles against the SkyBrief website (local or staging).

    cd cloud && npx wrangler d1 execute skybrief --local --file=schema.sql && npx wrangler dev --port 8787
    python tools/stress_cloud.py --runs 90 --url http://127.0.0.1:8787

Each run: sign up (with some bad tries), sign in, wrong password, pilot name, upload flights (some malformed),
read them back, check another pilot can't read them, leaderboard, share and download a checklist, report a bug,
sign out, delete the account. Every reply is checked: right status, JSON, and never a server error (500).
Don't point this at the live site: it makes real accounts.
"""
import argparse
import json
import random
import sys
import time
import uuid
import zlib

import requests


class Fail(Exception):
    pass


def check(cond, msg):
    if not cond:
        raise Fail(msg)


def run(base, rng):
    ip = f"10.{rng.randint(0, 255)}.{rng.randint(0, 255)}.{rng.randint(1, 254)}"   # local dev: one "visitor" per run
    S = requests.Session()
    S.headers["cf-connecting-ip"] = ip

    def call(method, path, body=None, token=None, raw=None, expect=None):
        h = {"Authorization": f"Bearer {token}"} if token else {}
        if raw is not None:
            r = S.request(method, base + path, data=raw, headers={**h, "content-type": "application/json"}, timeout=20)
        else:
            r = S.request(method, base + path, json=body, headers=h, timeout=20)
        check(r.status_code < 500, f"{method} {path} -> {r.status_code} {r.text[:200]}")
        if path.startswith("/api/"):
            try:
                js = r.json()
            except ValueError:
                raise Fail(f"{method} {path} didn't return JSON: {r.text[:120]}")
        else:
            js = None
        if expect is not None:
            check(r.status_code in (expect if isinstance(expect, tuple) else (expect,)),
                  f"{method} {path} {json.dumps(body)[:120] if body is not None else raw!r}: got {r.status_code} {r.text[:200]}, expected {expect}")
        return r.status_code, js

    # junk first: nothing should be a server error
    for path in ("/api/auth/register", "/api/auth/login", "/api/me/name", "/api/logbook", "/api/checklists", "/api/bugs", "/api/link/approve"):
        call("POST", path, raw=rng.choice(["{not json", "", "null", "[]", "42", '"str"', '{"email": 5}']))
    email = f"stress-{uuid.uuid4().hex[:10]}@{rng.choice(['example.com', 'test.dev', 'ÜNI.example'])}"
    pw = rng.choice(["correct horse battery", "Passw0rd!!", "ü✈ password 12345", "x" * 200])
    for bad in ({"email": "not-an-email", "password": pw}, {"email": email, "password": "short"}, {"email": None, "password": None}, {}):
        call("POST", "/api/auth/register", bad, expect=(400, 429))
    code, js = call("POST", "/api/auth/register", {"email": email, "password": pw}, expect=(200, 400))
    if code == 400 and "valid email" in js.get("error", ""):
        email = f"stress-{uuid.uuid4().hex[:10]}@example.com"
        call("POST", "/api/auth/register", {"email": email, "password": pw}, expect=200)
    call("POST", "/api/auth/register", {"email": email.upper(), "password": pw}, expect=400)       # already taken, any case
    call("POST", "/api/auth/login", {"email": email, "password": pw + "x"}, expect=401)
    _, js = call("POST", "/api/auth/login", {"email": email.upper(), "password": pw, "app": True}, expect=200)
    tok = js["token"]
    _, me = call("GET", "/api/me", token=tok, expect=200)
    check(me["email"] == email.lower(), f"me shows {me['email']}")
    call("GET", "/api/me", token="bogus" + tok[:10], expect=401)
    name = rng.choice(["Ace Pilot", "pilot_99", "Jo.Smith", "<script>x</script>", "A" * 80, "", "Café"])
    code, _ = call("POST", "/api/me/name", {"name": name}, token=tok, expect=(200, 400))
    if code == 400 or not name.strip():
        call("POST", "/api/me/name", {"name": f"Pilot {rng.randint(1, 9999)}"}, token=tok, expect=200)

    # flights
    ids = []
    for _ in range(rng.randint(1, 5)):
        fid = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]
        f = {"id": fid, "dep": rng.choice(["KSAN", "", None]), "arr": "KLAS", "minutes": rng.choice([47, 0, -5, "x"]),
             "landing": rng.choice([{"rate_fpm": -rng.randint(40, 900), "grade": rng.choice(["A+", "B", "F"]), "runway": "26L"}, {}, None, "bad"]),
             "track": [[32.7, -117.2, 100]] * rng.randint(0, 300), "callsign": rng.choice(["N601GX", "<b>x</b>"])}
        if rng.random() < .15:
            f.pop("id")
            call("POST", "/api/logbook", f, token=tok, expect=400)
            continue
        call("POST", "/api/logbook", f, token=tok, expect=200)
        call("POST", "/api/logbook", f, token=tok, expect=200)    # uploading the same flight twice is fine
        ids.append(fid)
    call("POST", "/api/logbook", {"id": "x"}, expect=401)        # not signed in
    _, lst = call("GET", "/api/logbook", token=tok, expect=200)
    got = {f["id"] for f in (lst.get("flights") or lst if isinstance(lst, list) else lst.get("flights", []))}
    check(set(ids) <= got, f"uploaded {len(ids)} flights, list has {len(got)}")
    if ids:
        call("GET", f"/api/logbook/{ids[0]}", token=tok, expect=200)
        # another pilot can't read it
        other = f"stress-{uuid.uuid4().hex[:10]}@example.com"
        call("POST", "/api/auth/register", {"email": other, "password": "another password"}, expect=200)
        _, js2 = call("POST", "/api/auth/login", {"email": other, "password": "another password"}, expect=200)
        call("GET", f"/api/logbook/{ids[0]}", token=js2["token"], expect=(403, 404))
        call("POST", "/api/me/delete", {}, token=js2["token"], expect=200)
    call("GET", "/api/logbook/..%2F..%2Fetc", token=tok, expect=(400, 404))
    call("GET", "/api/leaderboard", expect=200)
    call("GET", "/api/leaderboard?period=" + rng.choice(["week", "month", "all", "x' OR 1=1--"]), expect=200)

    # checklists
    lists = [{"phase": rng.choice(["PREFLIGHT", "TAXI_OUT", "APPROACH"]), "name": "Before start", "items": [["Battery", "ON"], ["APU", "START"]]}]
    code, js = call("POST", "/api/checklists", {"aircraft": rng.choice(["Global 6000", "<i>x</i>"]), "match": ["global"], "lists": lists}, token=tok, expect=200)
    cl_id = js.get("id") or js.get("code")
    check(cl_id, f"no checklist code in {js}")
    _, back = call("GET", f"/api/checklists/{cl_id}", expect=200)
    check(back.get("lists") == lists, "shared checklist came back different")
    call("POST", "/api/checklists", {"aircraft": "", "lists": []}, token=tok, expect=400)
    call("POST", "/api/checklists", {"aircraft": "Big", "lists": [{"items": [["x" * 1000, "y"]] * 100}]}, token=tok, expect=400)
    call("GET", "/api/checklists", expect=200)
    call("GET", "/api/checklists/does-not-exist", expect=404)

    # other bits
    call("POST", "/api/bugs", {"text": "stress test report " + uuid.uuid4().hex, "version": "0.6.0", "log": "x" * rng.randint(0, 50000)}, expect=(200, 429))
    call("POST", "/api/bugs", {"text": ""}, expect=(400, 429))
    _, lk = call("POST", "/api/link/start", {}, expect=200)
    call("GET", "/api/link/poll?code=" + str(lk.get("code", "")), expect=200)
    call("POST", "/api/link/approve", {"code": "nope"}, token=tok, expect=(400, 404))
    call("GET", "/api/update", expect=200)
    for page in ("/", "/setup", "/leaderboard", "/checklists", "/login", "/privacy", "/terms", "/no-such-page"):
        code, _ = call("GET", page)
        check(code in (200, 404) and (code == 404) == (page == "/no-such-page"), f"page {page} -> {code}")

    call("POST", "/api/auth/logout", {}, token=tok, expect=200)
    call("GET", "/api/me", token=tok, expect=401)                # signed out means signed out
    _, js = call("POST", "/api/auth/login", {"email": email, "password": pw}, expect=200)
    tok = js["token"]
    call("POST", "/api/me/delete", {}, token=tok, expect=200)
    call("GET", "/api/me", token=tok, expect=401)
    call("POST", "/api/auth/login", {"email": email, "password": pw}, expect=401)   # account really gone
    if cl_id:
        call("GET", f"/api/checklists/{cl_id}", expect=(200, 404))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=90)
    ap.add_argument("--url", default="http://127.0.0.1:8787")
    ap.add_argument("--json", default="")
    ap.add_argument("--local-db", default="", help="local wrangler D1 sqlite file: clears rate-limit counters between runs "
                    "(local dev sees every run as the same visitor)")
    a = ap.parse_args()
    if not a.local_db:
        import glob
        found = glob.glob("cloud/.wrangler/state/v3/d1/miniflare-D1DatabaseObject/*.sqlite")
        found = [f for f in found if not f.endswith("metadata.sqlite")]
        a.local_db = found[0] if found and "127.0.0.1" in a.url else ""
    passed, fails, t0 = 0, [], time.time()
    for i in range(a.runs):
        rng = random.Random(zlib.crc32(f"cloud:{i}".encode()))
        if a.local_db:
            import sqlite3
            con = sqlite3.connect(a.local_db)
            con.execute("DELETE FROM attempts")
            con.commit()
            con.close()
        try:
            run(a.url.rstrip("/"), rng)
            passed += 1
        except Exception as e:
            fails.append({"run": i, "error": f"{type(e).__name__}: {e}"[:500]})
            print(f"run {i}: {type(e).__name__}: {str(e)[:300]}")
    print(f"{'PASS' if passed == a.runs else 'FAIL'}  {passed:>3}/{a.runs}  Website and accounts (full sign-up to delete)  ({time.time() - t0:.0f}s)")
    if a.json:
        json.dump({"name": "Website and accounts (full sign-up to delete)", "runs": a.runs, "passed": passed, "failures": fails[:10]}, open(a.json, "w"))
    sys.exit(0 if passed == a.runs else 1)


if __name__ == "__main__":
    main()
