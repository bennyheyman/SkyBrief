import app as skybrief


def client():
    skybrief.app.config["TESTING"] = True
    return skybrief.app.test_client()


def test_post_needs_header():
    c = client()
    r = c.post("/api/copilot/command", data='{"text":"gear up"}', content_type="text/plain")
    assert r.status_code == 403


def test_foreign_host_blocked():
    c = client()
    assert c.get("/api/settings", headers={"Host": "evil.example.com"}).status_code == 403
    assert c.get("/api/settings").status_code == 200


def test_secrets_never_returned():
    c = client()
    ak, ok = "sk-ant-api03-" + "x" * 90, "sk-proj-" + "y" * 60
    c.post("/api/settings", json={"anthropic_key": ak, "openai_key": ok, "hoppie_logon": "abc"},
           headers={"X-SkyBrief": "1"})
    s = c.get("/api/settings").get_json()
    assert s["anthropic_key"] == "set" and s["openai_key"] == "set" and s["hoppie_logon"] == "set"
    assert "sk-" not in str(s)
    # saving "set" back must not overwrite the real key
    c.post("/api/settings", json={"anthropic_key": "set"}, headers={"X-SkyBrief": "1"})
    assert skybrief.config["anthropic_key"] == ak
    # a key cut off while pasting is refused with a clear reason, and the good key stays
    r = c.post("/api/settings", json={"anthropic_key": "sk-ant-api03-abcdefg"}, headers={"X-SkyBrief": "1"})
    assert r.status_code == 400 and "cut off" in r.get_json()["error"]
    assert skybrief.config["anthropic_key"] == ak
    # spaces and line breaks picked up while pasting are removed
    c.post("/api/settings", json={"anthropic_key": ak[:50] + " \n" + ak[50:]}, headers={"X-SkyBrief": "1"})
    assert skybrief.config["anthropic_key"] == ak
