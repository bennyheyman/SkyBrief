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
    c.post("/api/settings", json={"anthropic_key": "sk-ant-secret", "openai_key": "sk-secret", "hoppie_logon": "abc"},
           headers={"X-SkyBrief": "1"})
    s = c.get("/api/settings").get_json()
    assert s["anthropic_key"] == "set" and s["openai_key"] == "set" and s["hoppie_logon"] == "set"
    assert "sk-" not in str(s)
    # saving "set" back must not overwrite the real key
    c.post("/api/settings", json={"anthropic_key": "set"}, headers={"X-SkyBrief": "1"})
    assert skybrief.config["anthropic_key"] == "sk-ant-secret"
