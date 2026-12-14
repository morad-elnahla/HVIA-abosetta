"""Generated business scenarios. No client backup, network or operator DB required."""

import json
from copy import deepcopy
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select

from server import db, etl, reports
from server.alerts import upper_fence
from server.analytics import Period
from server.forecast import available_sales, candidates, errors, project
from server.intelligence import abc, classify, retention
from server.main import app, auth
from server.repository import snapshot
from server.validation import read_json

START = date(2026, 1, 1)


def day(n):
    return START + timedelta(days=n - 1)


def invoice(key, n, value, **extra):
    d = day(n).isoformat()
    i = dict(
        id=key,
        number=key,
        status="new",
        date=d,
        invoiceDate=d,
        createdAt=d + "T10:00:00Z",
        version=1,
        branchId="b",
        isDraft=False,
        accountPartyType="customer",
        accountPartyId="c",
        total=value,
        subtotal=value,
        discount=0,
        shippingCost=0,
        amountOnly=True,
        items=[],
        payments=[],
    )
    i.update(extra)
    return i


def receipt(n, value):
    return dict(
        id=str(n), receiptNumber=f"R{n}", date=day(n).isoformat(), amount=value, method="cash"
    )


@pytest.fixture
def batch():
    sale = invoice(
        "s1",
        1,
        19.99,
        amountOnly=False,
        subtotal=20,
        shippingCost=1,
        discount=1.01,
        items=[
            dict(
                name="  one   product ",
                qty=2,
                unitPrice=10,
                lineTotal=20,
                productId="missing",
                costPrice=0,
            )
        ],
        payments=[receipt(3, 21)],
        salesId="r",
    )
    rows = [
        sale,
        invoice("s2", 1, 10, branchId=None),
        invoice("s3", 8, 6, accountPartyId="absent"),
        invoice("s4", 9, 900, isDraft=True),
        invoice("s5", 10, 999, status="cancelled", cancelledAt="2026-01-11T15:00:00Z"),
        invoice("s6", 11, 5, status="completed"),
    ]
    stores = dict(
        branches=[dict(id="b", name="Branch")],
        customers=[dict(id="c", name="Account")],
        suppliers=[dict(id="v", name="Vendor", type="supplier")],
        sales=[dict(id="r", name="Rep")],
        products=[
            dict(id="p", sku="sku", name="Product", trackStock=True, costPrice=0, lowStock=0)
        ],
        inventoryBalances=[dict(id="stock", productId="p", locationId="warehouse", qty=-1)],
        invoices=rows,
        supplierPurchases=[
            dict(
                id="s1",
                number="s1",
                supplierId="v",
                date="2026-01-01",
                createdAt="2026-01-01T10:00:00Z",
                total=4,
                payments=[receipt(1, 2)],
                items=[dict(name="Product", qty=2, unitCost=2, lineTotal=4, productId="p")],
            )
        ],
        expenses=[dict(id="e", createdAt="2026-01-01T23:10:00Z", amount=3)],
        returns=[
            dict(
                id="t",
                invoiceId="s1",
                type="refund",
                date="2026-01-02",
                branchId="b",
                replacementValue=0,
                returnedValue=5,
            )
        ],
    )
    return dict(version=4, createdAt="2026-02-28T12:00:00Z", stores=stores)


@pytest.fixture
def engine(tmp_path, monkeypatch):
    engine = db.connect("sqlite:///" + str(tmp_path / "case.db"))
    db.meta.create_all(engine)
    monkeypatch.setattr(db, "engine", engine)
    monkeypatch.setattr(db, "DEMO", False)
    yield engine
    engine.dispose()


def load(batch, tmp_path):
    path = tmp_path / "test.json"
    path.write_text(json.dumps(batch), encoding="utf8")
    return etl.import_batch(path)


def test_flow_replay_rollback_and_warm_cache(batch, engine, tmp_path, monkeypatch):
    rows = batch["stores"]["invoices"]
    rows.append(deepcopy(rows[0]))
    result = load(batch, tmp_path)
    assert result["status"] == "imported"
    assert result["flow"]["invoices"] == dict(source=7, accepted=6, duplicates=1, rejected=0)
    assert result["rows"]["documents"] == 7 and result["flow"]["items"]["duplicates"] == 1
    assert load(batch, tmp_path)["status"] == "unchanged"
    original = snapshot(engine)
    reads = []

    def collect(conn, cursor, sql, *args):
        if sql.lstrip().upper().startswith("SELECT"):
            reads.append(sql)

    event.listen(engine, "before_cursor_execute", collect)
    assert snapshot(engine) is original
    assert len(reads) == 1 and "imports" in reads[0]
    rows[-1]["total"] = 99
    assert load(batch, tmp_path)["status"] == "rejected"
    rows.pop()
    batch["stores"]["returns"][0]["invoiceId"] = "private-unknown"
    bad = load(batch, tmp_path)
    assert bad["status"] == "rejected" and bad["flow"]["invoices"]["accepted"] == 0
    assert "private-unknown" not in json.dumps(bad)
    with engine.connect() as c:
        assert c.scalar(select(db.runs.c.id).where(db.runs.c.current)) == result["sha256"]
        assert c.scalar(select(db.events.c.amount).where(db.events.c.kind == "refund")) == 500
    batch["stores"]["returns"][0]["invoiceId"] = "s1"
    rows[1]["subtotal"] = rows[1]["total"] = 9
    assert load(batch, tmp_path)["status"] == "imported"
    refreshed = snapshot(engine)
    assert refreshed is not original and sum(r.total for r in refreshed.sales) == 3999
    monkeypatch.setattr(etl, "PIPELINE", "future")
    assert load(batch, tmp_path)["status"] == "imported"
    assert snapshot(engine).run.audit["pipeline"] == "future"
    assert load(batch, tmp_path)["status"] == "unchanged"


def test_ledger_and_periods_through_http(batch, engine, tmp_path, monkeypatch):
    assert load(batch, tmp_path)["status"] == "imported"
    monkeypatch.setitem(app.dependency_overrides, auth.authenticated, lambda: "admin")
    with TestClient(app) as c:

        def get(name, **p):
            r = c.get("/api/" + name, params=p)
            assert r.status_code == 200
            return r.json()

        r = get("report")
        assert r["totals"] == dict(count=4, sales=40.99, avg=10.25, paid=21)
        assert r["customers"] == 1 and r["recordedDays"] == 3
        assert get("report", branch="unknown")["totals"]["sales"] == 10
        assert get("report", branch="b")["totals"]["sales"] == 30.99
        k = get("views/kpis")
        assert k["discount"] == 1.01 and k["shipping"] == 1 and k["net"] == 35.99
        assert k["billedGap"] == 21 and k["overpaymentValue"] == 1.01
        assert k["repCoverage"] == 25 and k["amountOnlyValue"] == 21
        assert k["fullyPaid"] == 1 and k["overpaid"] == 1
        assert k["void"] == 1 and k["explicitCompleted"] == 1 and k["completed"] is None
        assert k["purchases"] == 4 and k["purchasePaid"] == 2
        assert all(k[x] is None for x in ("profit", "costOfSales", "margin", "outstanding"))
        assert get("views/kpis", branch="b")["expenses"] is None
        assert get("views/kpis", start="2026-01-11")["completed"] == 1
        assert get("views/kpis", end="2026-01-01")["receiptsByDate"] == 0
        assert get("views/kpis", start="2026-01-03", end="2026-01-03")["receiptsByDate"] == 21
        day2 = dict(start="2026-01-02", end="2026-01-02")
        assert get("views/kpis", **day2)["net"] == -5
        assert get("views/kpis", **day2)["expenses"] == 3
        assert get("report", **day2)["totals"]["avg"] is None
        assert get("report", **day2)["growth"] == -100
        assert get("report", start="2026-01-03", end="2026-01-03")["growth"] is None
        sales = get("views/sales")
        assert len(sales["rows"]) == 6 and sales["products"][0]["name"] == "one product"
        assert sales["pareto"]["namedValue"] == 20 and sales["products"][0]["prior"] is None
        assert get("views/forecast")["forecast"] is None
        stock = get("views/inventory")
        assert stock["zero"] == r["zeroStock"] == 1 and stock["catalogValue"] is None
        assert stock["reorder"] is None and stock["turnover"] is None
        quality = get("views/quality")["counts"]
        assert quality["missing_product"] == quality["missing_cost"] == quality["orphan_party"] == 1
        b = get("views/customers")
        assert b["behavior"]["unlinked"] == 1 and b["behavior"]["linkedSales"] == 34.99
        assert b["rows"][0]["rfm"] == dict(
            recency=0,
            frequency=3,
            monetary=34.99,
            visits=2,
            firstObserved="2026-01-01",
            segment="repeat",
            interval=10,
        )
        early = get("views/customers", end="2026-01-01")["behavior"]
        assert early["repeatRate"] == 100 and early["repeatDayRate"] == 0
        assert (
            get("views/customers", start="2026-01-08", branch="unknown")["rows"][0]["rfm"][
                "recency"
            ]
            == 10
        )


def test_unusable_batches_and_duplicates(batch):
    t = batch["stores"]
    for change in (
        dict(total=-1),
        dict(total=None),
        dict(total=19.991),
        dict(total="19.99"),
        dict(total=True),
        dict(subtotal=21),
        dict(isDraft="false"),
        dict(status="settled"),
        dict(branchId="bad"),
        dict(number="s2"),
        dict(date="2026-01-02"),
        dict(createdAt="2026-03-01T00:00:00Z"),
        dict(createdAt="2026-01-01"),
        dict(version=2),
        dict(payments=[receipt(2, 2), receipt(2, 3)]),
        dict(items=None),
    ):
        bad = deepcopy(batch)
        bad["stores"]["invoices"][0].update(change)
        with pytest.raises(ValueError):
            etl.transform(bad)
    for change in (
        dict(qty=0),
        dict(qty=-2),
        dict(qty=2.00001),
        dict(unitPrice=9),
        dict(lineTotal=22),
        dict(costPrice=-1),
    ):
        bad = deepcopy(batch)
        bad["stores"]["invoices"][0]["items"][0].update(change)
        with pytest.raises(ValueError):
            etl.transform(bad)
    for value in (b'{"id":1,"id":2}', b'{"x":NaN}'):
        with pytest.raises(ValueError):
            read_json(value)
    t["returns"][0]["returnedValue"] = 20
    with pytest.raises(ValueError, match="refund"):
        etl.transform(batch)
    t["returns"] = []
    t["invoices"] = []
    with pytest.raises(ValueError, match="No reportable"):
        etl.transform(batch)


def test_retention_exposure_and_thresholds():
    visits = {
        "old": [day(1)],
        "a": [day(5), day(12)],
        "b": [day(5), day(19)],
        "c": [day(9), day(17)],
    }
    cohorts = retention(visits, day(19), day(5))
    assert len(cohorts) == 1 and cohorts[0]["size"] == 3
    w = cohorts[0]["windows"]
    assert w[0] == dict(week=1, eligible=2, buyers=1, rate=50)
    assert w[1]["eligible"] == 0 and w[1]["rate"] is None
    cases = [
        (None, 0, 0, 0, "unobserved"),
        (30, 4, 600000, 50, "inactive"),
        (14, 3, 500000, 20, "review"),
        (2, 2, 500000, 12, "high_value"),
        (1, 3, 499999, 8, "frequent"),
        (0, 1, 999999, 2, "first_seen"),
        (7, 1, 800000, 7, "insufficient"),
        (1, 2, 900, 8, "repeat"),
    ]
    for r, v, m, a, expected in cases:
        assert classify(r, v, m, a) == expected


def test_abc_ties_boundaries_and_product_trends(batch, engine, tmp_path):
    assert abc({"a": 80, "b": 15, "c": 5, "d": 0}) == {
        "a": ("A", 80),
        "b": ("B", 95),
        "c": ("C", 100),
        "d": (None, 100),
    }
    assert abc({"a": 78, "b": 10, "c": 10, "d": 2})["c"] == ("A", 98)
    assert abc({"nil": 0})["nil"] == (None, None)
    sale = invoice(
        "other",
        11,
        30,
        amountOnly=False,
        items=[dict(name="one product", qty=3, lineTotal=30, unitPrice=10)],
    )
    batch["stores"]["invoices"].append(sale)
    load(batch, tmp_path)
    p = Period(snapshot(engine), day(6), day(10), "")
    assert reports.sales(p)["pareto"]["unseenSincePrevious"] == 1
    p = Period(snapshot(engine), day(7), day(11), "")
    assert p.products()[0]["change"] is None
    p = Period(snapshot(engine), day(6), day(11), "")
    assert p.products()[0]["change"] is None
    sale.update(date=day(10).isoformat(), invoiceDate=day(10).isoformat())
    load(batch, tmp_path)
    p = Period(snapshot(engine), day(6), day(10), "")
    assert p.products()[0]["priorQty"] == 2 and p.products()[0]["change"] == 50


def test_asof_versions_backfill_cancellation_and_branch(batch, engine, tmp_path):
    t = batch["stores"]
    old = deepcopy(t["invoices"][0])
    t["invoices"][0].update(
        version=2,
        branchId=None,
        total=29.99,
        subtotal=30,
        items=[dict(name="one", qty=1, unitPrice=30, lineTotal=30)],
        versions=[dict(at="2026-01-06T23:30:00Z", snapshot=old)],
    )
    t["invoices"][1]["createdAt"] = "2026-01-08T10:10:00Z"
    assert load(batch, tmp_path)["status"] == "imported"
    p = Period(snapshot(engine), day(1), day(11), "")
    assert available_sales(p, day(6)) == {day(1): 1999}
    assert available_sales(p, day(7)) == {day(1): 2999}
    assert available_sales(p, day(8))[day(1)] == 3999
    assert available_sales(p, day(10))[day(10)] == 99900
    assert day(10) not in available_sales(p, day(11))
    assert day(9) not in available_sales(p, day(11))
    p.branch = "b"
    assert available_sales(p, day(6))[day(1)] == 1999
    assert available_sales(p, day(7)) == {}


def test_forecast_chronology_and_error_denominators():
    assert errors([]) is None
    assert errors([(0, 100), (0, 0)]) == dict(mae=0.5, rmse=0.71, wape=None, days=2)
    assert errors([(300, 100), (100, 100)]) == dict(mae=1, rmse=1.41, wape=50, days=2)
    assert candidates([100] * 20 + [500]) == dict(naive=500, ma7=1100 / 7, ma21=2500 / 21, ses=200)
    data = [dict(day=day(n), sales=n) for n in range(1, 57)]
    f = project(data)
    assert f["validationBlocks"] == 5 and f["model"] == "naive"
    assert f["folds"][0]["origin"] == day(21) and f["folds"][0]["predictions"]["ma21"] == 11
    assert f["folds"][-1]["predictions"]["naive"] == 49
    assert f["comparison"]["naive"]["holdout"] == dict(days=7, mae=4, rmse=4.47, wape=7.55)
    assert f["points"][0]["day"] == day(57) and f["provisional"]
    for row in data[-7:]:
        row["sales"] = 9_999
    changed = project(data)
    assert changed["model"] == f["model"] and changed["mae"] != f["mae"]
    for k, v in f["comparison"].items():
        assert changed["comparison"][k]["tuning"] == v["tuning"]
    assert [r["predictions"] for r in changed["folds"]] == [r["predictions"] for r in f["folds"]]
    assert project(data[:28])["selection"] == "fixed_ma21"
    assert project(data[:27]) is None
    assert project([{**r, "sales": 0} if i % 3 else r for i, r in enumerate(data)]) is None
    with pytest.raises(ValueError, match="contiguous"):
        project(data[:20] + data[21:])


def test_robust_screens_and_limitations(batch, engine, tmp_path):
    assert upper_fence(list(range(19))) is None
    assert upper_fence([3] * 20 + [5000]) is None
    assert upper_fence(list(range(1, 21))) == 43.75
    s = batch["stores"]
    s["returns"] = []
    s["invoices"] = [invoice(f"x{n}", 1, n) for n in range(1, 21)] + [
        invoice("big", 2, 1000),
        invoice("small", 25, 1, accountPartyId=None),
    ]
    load(batch, tmp_path)
    p = Period(snapshot(engine), day(1), day(25), "")
    alerts = {a["kind"]: a for a in p.alerts()}
    assert {"unusual_sale", "concentration", "inactivity", "stock"} <= alerts.keys()
    assert alerts["unusual_sale"]["basis"] == "screen"
    assert all(
        a[k]
        for a in alerts.values()
        for k in ["rule", "limitation", "evidence", "severity", "action"]
    )
    assert "unusual_purchase" not in alerts
    narrow = Period(p.snap, day(2), day(2), "")
    assert "unusual_sale" not in [a["kind"] for a in narrow.alerts()]
    past = Period(p.snap, day(13), day(24), "")
    assert "decline" in [a["kind"] for a in past.alerts()]


def test_zero_sales_missing_stock_and_no_cohort_evidence(batch, engine, tmp_path):
    t = batch["stores"]
    t.update(
        invoices=[invoice("free", 1, 0)],
        inventoryBalances=[],
        returns=[],
        expenses=[],
        supplierPurchases=[],
    )
    assert load(batch, tmp_path)["status"] == "imported"
    p = Period(snapshot(engine), day(1), day(1), "")
    assert p.overview()["totals"]["avg"] == 0
    assert reports.stock(p)["zero"] == 0 and reports.stock(p)["rows"][0]["qty"] is None
    b = reports.people(p)["behavior"]
    assert b["topShare"] is None and b["medianGap"] is None and b["churn"] is None
    assert b["cohorts"][0]["windows"][0]["rate"] is None
    assert not p.products()


def test_purchase_absence_and_unsafe_references(batch):
    data = batch["stores"]
    _, facts, audit = etl.transform(batch)
    purchase = next(x for x in facts["documents"] if x["kind"] == "purchase")
    assert purchase["status"] == "unmarked" and audit["counts"]["unmarked_purchases"] == 1
    po = data["supplierPurchases"][0]
    po["supplierId"] = "missing"
    with pytest.raises(ValueError):
        etl.transform(batch)
    po["supplierId"] = "v"
    po["items"][0]["productId"] = "not-a-product"
    with pytest.raises(ValueError):
        etl.transform(batch)
    po["items"][0]["productId"] = "p"
    data["inventoryBalances"].append({**data["inventoryBalances"][0], "id": "second"})
    with pytest.raises(ValueError):
        etl.transform(batch)
    data["inventoryBalances"].pop()
    data["invoices"].append({**data["invoices"][0], "isDraft": 0})
    with pytest.raises(ValueError, match="duplicate"):
        etl.transform(batch)
