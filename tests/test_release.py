"""Deployment gates and demo provenance, independent of private files."""

import secrets

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from server import db, demo, etl
from server.cli import admin
from server.main import app


@pytest.fixture
def showcase(tmp_path, monkeypatch):
    engine = db.connect("sqlite:///" + str(tmp_path / "show.db"))
    db.meta.create_all(engine)
    monkeypatch.setattr(db, "engine", engine)
    monkeypatch.setattr(db, "SHOWCASE", True)
    monkeypatch.setattr(db, "DEMO", False)
    yield engine
    engine.dispose()


def test_seed_is_deterministic_and_non_destructive(showcase):
    assert demo.payload() == demo.payload()
    assert demo.seed(showcase)
    with showcase.connect() as c:
        assert demo.has_seed(c)
    assert not demo.seed(showcase)
    with pytest.raises(ValueError):
        etl._commit(demo.generate(), "different", showcase)
    with showcase.begin() as c:
        c.execute(db.runs.update().values(id="unrelated"))
    with pytest.raises(ValueError, match="empty"):
        demo.seed(showcase)
    with showcase.connect() as c:
        assert c.scalar(select(db.runs.c.id)) == "unrelated"
        assert not demo.has_seed(c)


def test_existing_accounts_prevent_initialization(showcase):
    with showcase.begin() as c:
        c.execute(db.users.insert().values(id="existing", password="unused"))
    with pytest.raises(ValueError, match="empty"):
        demo.seed(showcase)
    with showcase.connect() as c:
        assert c.scalar(select(db.users.c.id)) == "existing"


def test_https_operator_flow_and_wrong_dataset(showcase, monkeypatch):
    key = secrets.token_urlsafe(26)
    headers = {"x-abo-setta": "1"}
    with TestClient(app, base_url="https://testserver") as c:
        assert c.get("/health").status_code == 503
        demo.seed(showcase)
        admin(key)
        with pytest.raises(ValueError, match="already"):
            admin(secrets.token_urlsafe(28))
        monkeypatch.setattr(db, "PROD", True)
        assert c.get("/health").status_code == 200
        assert c.get("/api/report").status_code == 401
        body = {"username": "admin", "password": key}
        login = c.post("/api/login", headers=headers, json=body)
        assert login.is_success
        assert all(
            x in login.headers["set-cookie"].lower()
            for x in ["secure", "httponly", "samesite=strict"]
        )
        assert c.get("/api/views/quality").json()["synthetic"]
        assert c.get("/api/report").is_success
        with showcase.begin() as conn:
            conn.execute(db.runs.update().values(id="other"))
        assert c.get("/health").status_code == 503
        assert c.get("/api/report").status_code == 503
        assert c.post("/api/logout", headers=headers).is_success
        assert c.post("/api/login", headers=headers, json=body).status_code == 503
