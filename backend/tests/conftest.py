import os
import sys
import uuid

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ASKDOCS_DB", str(tmp_path / "t.db"))
    from app import config, db, main
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    db.init(str(tmp_path / "t.db"))
    main.limiter._hits.clear()
    from app import admin
    admin.login_limiter._hits.clear()
    with TestClient(main.app) as c:
        yield c


@pytest.fixture()
def ws():
    return {"X-Workspace": uuid.uuid4().hex}
