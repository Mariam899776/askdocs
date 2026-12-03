import io

from tests.test_api import upload


def test_first_run_setup_then_closed(client):
    assert client.get("/api/admin/status").json() == {"configured": False}
    assert client.post("/api/admin/setup", json={"password": "short"}).status_code == 400
    r = client.post("/api/admin/setup", json={"password": "correct horse battery"})
    assert r.status_code == 201 and r.json()["token"]
    assert client.get("/api/admin/status").json() == {"configured": True}
    # second visitor cannot take over
    assert client.post("/api/admin/setup", json={"password": "attacker-password"}).status_code == 409


def test_login_and_wrong_password(client):
    client.post("/api/admin/setup", json={"password": "correct horse battery"})
    assert client.post("/api/admin/login", json={"password": "nope nope nope"}).status_code == 401
    assert client.post("/api/admin/login", json={"password": "correct horse battery"}).status_code == 200


def test_login_rate_limited(client):
    client.post("/api/admin/setup", json={"password": "correct horse battery"})
    codes = [client.post("/api/admin/login", json={"password": f"wrong-{i}-pass"}).status_code for i in range(12)]
    assert 429 in codes


def test_stats_require_token_and_show_usage(client, ws):
    assert client.get("/api/admin/stats").status_code == 401
    assert client.get("/api/admin/stats", headers={"X-Admin-Token": "bogus"}).status_code == 401
    tok = client.post("/api/admin/setup", json={"password": "correct horse battery"}).json()["token"]
    upload(client, ws)
    client.post("/api/ask", json={"question": "How many hours do cats sleep?"}, headers=ws)
    client.post("/api/ask", json={"question": "What is the capital of Mongolia?"}, headers=ws)
    s = client.get("/api/admin/stats", headers={"X-Admin-Token": tok}).json()
    assert s["documents"] == 1 and s["questions"] == 2 and s["answered"] == 1 and s["refused"] == 1
    assert s["unanswered"][0]["question"].startswith("What is the capital")
    assert "Cats sleep" not in str(s)          # document text is never exposed


def test_logout_invalidates_token(client):
    tok = client.post("/api/admin/setup", json={"password": "correct horse battery"}).json()["token"]
    h = {"X-Admin-Token": tok}
    assert client.get("/api/admin/stats", headers=h).status_code == 200
    client.post("/api/admin/logout", headers=h)
    assert client.get("/api/admin/stats", headers=h).status_code == 401


def test_admin_can_delete_workspace(client, ws):
    tok = client.post("/api/admin/setup", json={"password": "correct horse battery"}).json()["token"]
    upload(client, ws)
    wid = ws["X-Workspace"]
    assert client.delete(f"/api/admin/workspaces/{wid}", headers={"X-Admin-Token": tok}).status_code == 204
    assert client.get("/api/documents", headers=ws).json()["documents"] == []
