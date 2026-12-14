"""Tests use an isolated temporary database. Never replace the operator's database."""

import json
import secrets
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from server import auth, db
from server.cli import admin
from server.etl import cents, ingest, transform
from server.forecast import project
from server.main import app

HEADERS = {"x-abo-setta": "1"}


@pytest.fixture
def database(tmp_path, monkeypatch):
    engine = db.connect("sqlite:///" + str(tmp_path / "test.db"))
    db.meta.create_all(engine)
    monkeypatch.setattr(db, "engine", engine)
    monkeypatch.setattr(db, "DEMO", False)
    auth.attempts.clear()
    yield engine
    engine.dispose()


@pytest.fixture
def client(database):
    pwd = secrets.token_urlsafe()
    admin(pwd)
    with TestClient(app) as client:
        login = client.post(
            "/api/login", headers=HEADERS, json={"username": "admin", "password": pwd}
        )
        assert login.status_code == 200
        assert "httponly" in login.headers["set-cookie"].lower()
        yield client


@pytest.fixture
def source(tmp_path):
    path = next(Path(".").glob("AboSetta*.json"), None)
    if not path:
        from server.demo import payload

        path = tmp_path / "synthetic.json"
        path.write_bytes(payload())
    return path


@pytest.fixture
def snapshot(database, source):
    assert ingest(source, database)
    return json.loads(source.read_text(encoding="utf-8-sig"), parse_float=Decimal)["stores"]


def test_protected_routes(database):
    with TestClient(app) as c:
        assert c.get("/health").status_code == 200
        for path in ["report", "views/sales", "session", "views/customers"]:
            assert c.get("/api/" + path).status_code == 401
        for path in ["private/local-password.txt", "local.db", "backup.json", "api/bad", ".env"]:
            assert c.get("/" + path).status_code == 404
        assert c.post("/api/login", json={}).status_code == 403
        assert c.post("/api/login", headers=HEADERS, json={}).status_code == 422


def test_login_throttle(database):
    with TestClient(app) as c:
        for n in range(9):
            res = c.post(
                "/api/login", headers=HEADERS, json={"username": "missing", "password": "wrong"}
            )
            assert res.status_code == (401 if n < 8 else 429)


def test_empty_and_logout(client):
    assert client.get("/api/report").status_code == 404
    assert client.post("/api/logout", headers=HEADERS).status_code == 200
    assert client.get("/api/session").status_code == 401


def test_demo_cannot_query_real_data(client, monkeypatch):
    monkeypatch.setattr(db, "DEMO", True)
    assert client.get("/api/session").json()["user"] == "demo"
    assert client.get("/api/report").status_code == 404
    assert client.get("/api/views/customers").status_code == 404
    with pytest.raises(ValueError):
        ingest(Path("ignored"))


def test_idempotent_import_and_relationships(snapshot, database, source):
    assert not ingest(source, database)
    with database.connect() as c:
        assert c.scalar(select(func.count()).select_from(db.documents)) == len(
            snapshot["invoices"]
        ) + len(snapshot["supplierPurchases"])
        assert c.scalar(select(func.count()).select_from(db.runs)) == 1
    with pytest.raises(IntegrityError), database.begin() as c:
        c.execute(
            db.payments.insert().values(id="test", document="missing", method="cash", amount=0)
        )


def test_invalid_import_rolls_back(snapshot, database, source, tmp_path):
    raw = json.loads(source.read_text(encoding="utf-8-sig"))
    raw["stores"]["returns"][0]["invoiceId"] = "missing"
    path = tmp_path / "broken.json"
    path.write_text(json.dumps(raw))
    with pytest.raises(IntegrityError):
        ingest(path, database)
    assert not ingest(source, database)
    raw["stores"]["invoices"][0]["total"] += 1
    with pytest.raises(ValueError):
        transform(raw)


def test_bad_numbers_and_schema():
    assert cents("1.005") == 101
    for x in ["-1", "Infinity", "NaN"]:
        with pytest.raises(ValueError):
            cents(x)
    with pytest.raises(ValueError):
        transform({"version": 3})


def test_duplicate_rules(source):
    raw = json.loads(source.read_text(encoding="utf-8-sig"))
    rows = raw["stores"]["invoices"]
    rows.append(rows[0].copy())
    assert transform(raw)[2]["counts"]["duplicates"] == 1
    rows[-1]["total"] += 10
    with pytest.raises(ValueError):
        transform(raw)


def test_aggregate_parity(snapshot, client):
    active = [i for i in snapshot["invoices"] if i["status"] != "cancelled" and not i["isDraft"]]
    res = client.get("/api/report")
    assert res.headers["cache-control"] == "no-store"
    r = res.json()
    window = f"?start={r['first']}&end={r['last']}"
    all_data = client.get("/api/report" + window).json()
    t = all_data["totals"]
    assert t["sales"] == pytest.approx(float(sum(i["total"] for i in active)))
    assert t["count"] == len(active)
    assert t["avg"] == round(t["sales"] / t["count"], 2)
    assert t["paid"] == pytest.approx(
        float(sum(p["amount"] for i in active for p in i["payments"]))
    )
    assert sum(d["count"] for d in r["days"]) == r["totals"]["count"]
    assert all_data["previous"] is None
    for branch in r["split"]:
        subset = client.get("/api/report", params={"branch": branch["id"]}).json()
        assert subset["totals"]["sales"] == branch["sales"]
    k = client.get("/api/views/kpis" + window).json()
    assert k["returns"] == sum(i["returnedValue"] for i in snapshot["returns"])
    assert k["net"] == pytest.approx(t["sales"] - k["returns"])
    assert k["expenses"] == sum(i["amount"] for i in snapshot["expenses"])
    assert k["purchases"] == pytest.approx(
        float(
            sum(i["total"] for i in snapshot["supplierPurchases"] if i.get("status") != "cancelled")
        )
    )
    assert client.get("/api/report?branch=nope").status_code == 422
    assert client.get("/api/report?start=oops").status_code == 422


def test_details_and_quality(snapshot, client):
    for name in ["customers", "suppliers", "inventory", "sales", "quality", "kpis", "forecast"]:
        r = client.get("/api/views/" + name)
        assert r.status_code == 200
        for blocked in ["phone", "email", "passwordHash", "address", "notes"]:
            assert '"' + blocked + '"' not in r.text
    report = client.get("/api/report").json()
    customers = client.get("/api/views/customers").json()
    assert customers["active"] == report["customers"]
    assert customers["total"] == client.get("/api/views/kpis").json()["parties"]["customer"]
    assert client.get("/api/views/inventory").json()["zero"] == sum(
        r["qty"] == 0 for r in snapshot["inventoryBalances"]
    )


def test_forecast_holdout():
    def series(n, x):
        return [{"day": date(2026, 1, 1) + timedelta(days=i), "sales": x} for i in range(n)]

    assert project(series(27, 1)) is None
    assert project(series(28, 0)) is None
    values = series(28, 10)
    for i in values[-7:]:
        i["sales"] = 13
    f = project(values)
    assert f["mae"] == 3 and f["daily"] == 11 and f["week"] == 77
    assert len(f["points"]) == 7 and f["points"][0]["day"] == date(2026, 1, 29)


def test_production_rejects_local_db(monkeypatch):
    monkeypatch.setattr(db, "PROD", True)
    with pytest.raises(RuntimeError):
        db.connect("sqlite:///local.db")
    with pytest.raises(RuntimeError):
        db.connect("postgresql://localhost/test?sslmode=disable")
