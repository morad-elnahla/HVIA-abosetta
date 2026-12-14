"""Deterministic portfolio fixture. Never reads a backup, an account or a network resource."""

import hashlib
import json
from datetime import date, timedelta
from functools import lru_cache
from random import Random


def generate():
    rng = Random(867001)
    closing = date(2025, 6, 30)

    def day(n):
        return (closing - timedelta(days=83 - n)).isoformat()

    def instant(n):
        return day(n) + "T10:30:00Z"

    def payment(code, value, n):
        return dict(
            id=code,
            receiptNumber="RC-" + code,
            method=rng.choice(["نقدي", "تحويل", "بطاقة"]),
            amount=value,
            date=day(n),
        )

    branches = [
        dict(id=f"b{i}", name=name)
        for i, name in enumerate(["فرع النخيل", "فرع الندى", "فرع الواحة"], 1)
    ]
    customers = [
        dict(id=f"c{i}", name=f"عميل تجريبي {i:02}", createdAt=instant(0)) for i in range(1, 49)
    ]
    vendors = [
        dict(
            id=f"v{i}",
            name=f"جهة توريد تجريبية {i:02}",
            type="importer" if i % 3 == 0 else "supplier",
        )
        for i in range(1, 19)
    ]
    reps = [dict(id=f"r{i}", name=f"مندوب تجريبي {i:02}") for i in range(1, 5)]
    products = []
    balances = []
    movements = []
    names = [
        "دفتر رسم",
        "أقلام ألوان",
        "حقيبة قماش",
        "مقلمة",
        "ملف أوراق",
        "ورق طباعة",
        "دفتر ملاحظات",
        "حافظة مستندات",
        "منظم مكتب",
        "تقويم مكتبي",
        "لوح كتابة",
        "مجموعة فرش",
    ]
    for i in range(36):
        key = f"p{i}"
        name = names[i % 12] + " " + ["صغير", "وسط", "كبير"][i // 12]
        products.append(
            dict(
                id=key,
                name=name,
                sku=f"DEMO-{i:03}",
                costPrice=25 + (17 * i) % 90,
                trackStock=True,
                lowStock=6,
            )
        )
        qty = 0 if i < 4 else rng.randint(2, 110)
        balances.append(dict(id=f"stock-{i}", productId=key, locationId="مخزن العرض", qty=qty))
        movements.append(
            dict(
                id=f"opening-{i}", type="opening", productId=key, locationId="مخزن العرض", delta=qty
            )
        )
    sales = []
    purchases = []
    expenses = []
    for n in range(84):
        # A late shift in the level makes the last-day baseline worth testing.
        count = rng.randint(4, 8) if n < 76 else 9
        for j in range(count):
            code = f"D-{len(sales) + 1:04}"
            party = rng.choice(customers[:43] if n < 77 else customers)
            kind = "customer"
            if j == 2 and n % 3 == 0:
                party = rng.choice(vendors)
                kind = party["type"]
            branch = rng.choices(["b1", "b2", "b3", None], [45, 30, 20, 5])[0]
            items = []
            for _ in range(rng.randint(1, 3)):
                item = products[int((rng.random() ** 2) * len(products))]
                qty = rng.randint(1, 6)
                price = item["costPrice"] * 2
                linked = rng.random() > 0.1
                items.append(
                    dict(
                        name=item["name"],
                        qty=qty,
                        unitPrice=price,
                        lineTotal=qty * price,
                        manual=not linked,
                        trackStock=False,
                        productId=item["id"] if linked else None,
                        costPrice=item["costPrice"] if linked else None,
                    )
                )
            if n % 13 == 0 and j == 1:
                items = []
            subtotal = sum(i["lineTotal"] for i in items) if items else 300
            discount = 10 if j == 0 else 0
            total = subtotal - discount
            cancel = n % 19 == 3 and j == 1
            late = n % 7 == 0 and j == 3
            paid = total if j % 4 else total // 2
            sales.append(
                dict(
                    id=code,
                    number=code,
                    date=day(n),
                    invoiceDate=day(n),
                    createdAt=instant(min(n + int(late), 83)),
                    version=1,
                    versions=[],
                    status="cancelled" if cancel else "new",
                    cancelledAt=instant(n) if cancel else None,
                    isDraft=False,
                    branchId=branch,
                    accountPartyId=party["id"],
                    accountPartyType=kind,
                    salesId=rng.choice(reps)["id"] if j != 3 else None,
                    total=total,
                    subtotal=subtotal,
                    discount=discount,
                    shippingCost=0,
                    amountOnly=not items,
                    items=items,
                    payments=[] if cancel else [payment(code, paid, min(83, n + int(j == 1)))],
                )
            )
        if n % 4 == 0:
            expenses.append(dict(id=f"E-{n}", createdAt=instant(n), amount=rng.randint(40, 750)))
        if n < 75 and n % 2 == 0:
            item = rng.choice(products)
            code = f"PO-{n:03}"
            qty = rng.randint(10, 60)
            value = qty * item["costPrice"]
            purchases.append(
                dict(
                    id=code,
                    number=code,
                    supplierId=vendors[(n // 2) % 18]["id"],
                    date=day(n),
                    invoiceDate=day(n),
                    createdAt=instant(n),
                    branchId="b1" if n % 4 else None,
                    total=value,
                    payments=[payment(code, value, n)],
                    items=[
                        dict(
                            name=item["name"],
                            productId=item["id"],
                            qty=qty,
                            unitCost=item["costPrice"],
                            lineTotal=value,
                        )
                    ],
                )
            )
    refunds = [
        dict(
            id=f"R-{i}",
            type="refund",
            invoiceId=r["id"],
            date=r["date"],
            branchId=r["branchId"],
            replacementValue=0,
            returnedValue=10,
            cashEffect=0,
        )
        for i, r in enumerate(sales[::101])
        if r["status"] == "new"
    ]
    return dict(
        version=4,
        createdAt=instant(83),
        stores=dict(
            branches=branches,
            customers=customers,
            sales=reps,
            suppliers=vendors,
            products=products,
            inventoryBalances=balances,
            inventoryMovements=movements,
            invoices=sales,
            supplierPurchases=purchases,
            expenses=expenses,
            returns=refunds,
            ledger=[],
        ),
    )


def payload():
    return json.dumps(generate(), sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode(
        "utf-8"
    )


@lru_cache(maxsize=1)
def digest():
    return hashlib.sha256(payload()).hexdigest()


def seed(engine):
    from .etl import _commit

    return _commit(generate(), digest(), engine, seed_only=True)[0]


def has_seed(conn):
    from sqlalchemy import select

    from . import db
    from .etl import PIPELINE

    row = conn.execute(select(db.runs).where(db.runs.c.current)).mappings().first()
    return bool(
        row
        and row.id == digest()
        and row.audit.get("synthetic")
        and row.audit.get("pipeline") == PIPELINE
    )


def require_seed(conn):
    if not has_seed(conn):
        raise ValueError("Initialize the dedicated showcase first")
