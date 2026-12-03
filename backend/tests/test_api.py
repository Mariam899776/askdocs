import io
import os

SAMPLE = os.path.join(os.path.dirname(__file__), "..", "samples", "remote-work-policy.pdf")


def upload(client, ws, name="a.txt", data=b"Cats sleep sixteen hours a day. Dogs bark loudly at strangers.\n\nBirds can fly."):
    return client.post("/api/documents", files={"file": (name, io.BytesIO(data))}, headers=ws)


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok", "mode": "extractive"}


def test_requires_workspace_header(client):
    assert client.get("/api/documents").status_code == 400
    assert client.get("/api/documents", headers={"X-Workspace": "short"}).status_code == 400


def test_upload_list_delete(client, ws):
    r = upload(client, ws)
    assert r.status_code == 201 and r.json()["chunks"] >= 1
    docs = client.get("/api/documents", headers=ws).json()["documents"]
    assert [d["name"] for d in docs] == ["a.txt"]
    assert client.delete(f"/api/documents/{r.json()['id']}", headers=ws).status_code == 204
    assert client.get("/api/documents", headers=ws).json()["documents"] == []


def test_rejects_bad_types_and_empty(client, ws):
    assert upload(client, ws, "x.exe", b"MZ....").status_code == 400
    assert upload(client, ws, "e.txt", b"").status_code == 400
    assert upload(client, ws, "bad.pdf", b"%PDF-1.4 garbage").status_code == 400


def test_ask_requires_documents(client, ws):
    assert client.post("/api/ask", json={"question": "hello there"}, headers=ws).status_code == 400


def test_ask_returns_cited_answer(client, ws):
    upload(client, ws)
    r = client.post("/api/ask", json={"question": "How many hours do cats sleep?"}, headers=ws).json()
    assert "sixteen" in r["answer"] and "[1]" in r["answer"]
    assert r["sources"][0]["document"] == "a.txt" and r["mode"] == "extractive"


def test_unanswerable_question_says_not_found(client, ws):
    upload(client, ws)
    r = client.post("/api/ask", json={"question": "What is the capital of Mongolia?"}, headers=ws).json()
    assert r["mode"] == "none" and "couldn't find" in r["answer"]


def test_workspaces_are_isolated(client, ws):
    import uuid
    other = {"X-Workspace": uuid.uuid4().hex}
    upload(client, ws)
    assert client.get("/api/documents", headers=other).json()["documents"] == []
    assert client.post("/api/ask", json={"question": "cats sleep hours"}, headers=other).status_code == 400
    doc_id = client.get("/api/documents", headers=ws).json()["documents"][0]["id"]
    assert client.delete(f"/api/documents/{doc_id}", headers=other).status_code == 404


def test_document_limit(client, ws, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "MAX_DOCS_PER_WORKSPACE", 2)
    assert upload(client, ws, "1.txt").status_code == 201
    assert upload(client, ws, "2.txt").status_code == 201
    r = upload(client, ws, "3.txt")
    assert r.status_code == 400 and "limit" in r.json()["detail"]


def test_size_limit(client, ws, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "MAX_UPLOAD_BYTES", 100)
    assert upload(client, ws, "big.txt", b"word " * 100).status_code == 400


def test_sample_pdf_page_citation(client, ws):
    assert client.post("/api/samples", headers=ws).status_code == 201
    assert client.post("/api/samples", headers=ws).status_code == 409
    r = client.post("/api/ask", json={"question": "How much is the home office stipend?"}, headers=ws).json()
    assert "8,000" in r["answer"]
    assert r["sources"][0]["page"] == 2


def test_rate_limit_on_ask(client, ws, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "ASKS_PER_MINUTE", 3)
    upload(client, ws)
    codes = [client.post("/api/ask", json={"question": "cats sleep"}, headers=ws).status_code for _ in range(5)]
    assert codes[:3] == [200] * 3 and codes[3:] == [429, 429]


def test_history_recorded(client, ws):
    upload(client, ws)
    client.post("/api/ask", json={"question": "cats sleep hours"}, headers=ws)
    h = client.get("/api/history", headers=ws).json()["history"]
    assert h[0]["question"] == "cats sleep hours"


def test_document_scope_filter(client, ws):
    a = upload(client, ws, "a.txt", b"The sky is blue because of Rayleigh scattering of sunlight.").json()
    upload(client, ws, "b.txt", b"Bananas are rich in potassium and grow in tropical regions.")
    r = client.post("/api/ask", json={"question": "why is the sky blue", "document_ids": [a["id"]]}, headers=ws).json()
    assert r["sources"][0]["document"] == "a.txt"


def test_llm_mode_uses_model_and_falls_back(client, ws, monkeypatch):
    from app import answer, config
    upload(client, ws)
    monkeypatch.setattr(config, "LLM_API_KEY", "k")
    monkeypatch.setattr(answer, "llm_answer", lambda q, h: "Cats sleep 16 hours [1].")
    r = client.post("/api/ask", json={"question": "How many hours do cats sleep?"}, headers=ws).json()
    assert r["mode"] == "llm" and r["answer"].startswith("Cats sleep 16")

    def boom(q, h):
        raise RuntimeError("down")
    monkeypatch.setattr(answer, "llm_answer", boom)
    r = client.post("/api/ask", json={"question": "How many hours do cats sleep?"}, headers=ws).json()
    assert r["mode"] == "extractive"
