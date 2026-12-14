"""Transactional v4 ingestion, source identity and transformation lineage."""

import hashlib
from collections import Counter
from datetime import UTC, datetime

from sqlalchemy import func, select, text

from . import db
from .validation import (
    CAIRO,
    amount,
    boolean,
    calendar,
    clean,
    cost,
    invoice_day,
    local_day,
    number,
    quantity,
    read_json,
    records,
    revision_chain,
    timestamp,
    unique,
)
from .validation import cents as cents

PIPELINE = "v4.3"
INACTIVE = {"cancelled", "draft"}


def transform(raw):
    try:
        return _transform(raw)
    except (KeyError, TypeError, AttributeError, IndexError) as exc:
        raise ValueError("Invalid v4 structure or required field missing") from exc


def _transform(raw):
    if type(raw["version"]) is not int or raw["version"] != 4:
        raise ValueError("Expected backup version 4")
    source = timestamp(raw["createdAt"])
    cutoff = source.astimezone(CAIRO).date()
    stores = raw["stores"]
    data = {t.name: [] for t in db.facts}
    counts = Counter()
    flow = {}

    def store(key, optional=False):
        rows = stores.get(key, []) if optional else stores[key]
        known = unique(rows)
        counts["duplicates"] += len(rows) - len(known)
        flow[key] = dict(
            source=len(rows), accepted=len(known), duplicates=len(rows) - len(known), rejected=0
        )
        return known

    shops = store("branches")

    def branch(row):
        key = row.get("branchId")
        if key in (None, ""):
            return None
        if key not in shops or key == "unknown":
            raise ValueError("Invalid branch")
        return key

    for k, b in shops.items():
        if k == "unknown":
            raise ValueError("Reserved branch ID")
        data["branches"].append(dict(id=k, name=clean(b["name"])))
    reps = store("sales", True)
    for k, r in reps.items():
        data["representatives"].append(dict(id=k, name=clean(r["name"])))
    people = {}
    for group in ["customers", "suppliers"]:
        for k, p in store(group).items():
            kind = "customer" if group == "customers" else p["type"]
            if k in people or (group == "suppliers" and kind not in ("supplier", "importer")):
                raise ValueError("Invalid party")
            people[k] = kind
            data["parties"].append(dict(id=k, name=clean(p["name"]), kind=kind))
    products = store("products")
    for k, p in products.items():
        threshold = quantity(p["lowStock"])
        if threshold < 0:
            raise ValueError("Invalid threshold")
        data["products"].append(
            dict(
                id=k,
                name=clean(p["name"]),
                sku=clean(p["sku"]),
                tracked=boolean(p["trackStock"]),
                threshold=threshold,
                unit_cost=cost(p.get("costPrice")),
            )
        )
    positions = set()
    for k, b in store("inventoryBalances").items():
        pos = (b["productId"], clean(b["locationId"]))
        if pos[0] not in products or pos in positions:
            raise ValueError("Duplicate or orphan stock position")
        positions.add(pos)
        data["balances"].append(dict(id=k, product=pos[0], location=pos[1], qty=quantity(b["qty"])))
    numbers = set()
    receipts = set()
    receipt_numbers = set()
    sales = {}
    for group, kind in [("invoices", "sale"), ("supplierPurchases", "purchase")]:
        for k, r in store(group).items():
            sale = kind == "sale"
            status = r.get("status")
            if not sale and "status" not in r:
                # v4 omits status on ordinary purchase records. Preserve the absence.
                status = "unmarked"
                counts["unmarked_purchases"] += 1
            elif status not in ("new", "posted", "completed", "cancelled", "draft"):
                raise ValueError("Unknown status")
            if boolean(r["isDraft"] if sale else r.get("isDraft", False)) and status != "cancelled":
                status = "draft"
            if boolean(r.get("archived", False)) and status not in INACTIVE:
                raise ValueError("Unexpected archived document")
            valid = status not in INACTIVE
            day = invoice_day(r)
            entered = timestamp(r["createdAt"])
            voided = local_day(r["cancelledAt"]) if r.get("cancelledAt") else None
            if (
                entered > source
                or day > cutoff
                or (status == "cancelled" and not voided)
                or (
                    voided
                    and (
                        voided < entered.astimezone(CAIRO).date()
                        or voided > cutoff
                        or status != "cancelled"
                    )
                )
            ):
                raise ValueError("Inconsistent invoice times")
            code = clean(r["number"])
            if (kind, code) in numbers:
                raise ValueError("Repeated invoice number")
            numbers.add((kind, code))
            total = amount(r["total"])
            discount = amount(r["discount"] if sale else r.get("discount", 0))
            shipping = amount(r["shippingCost"] if sale else r.get("shippingCost", 0))
            party = r.get("accountPartyId" if sale else "supplierId")
            ptype = r["accountPartyType"] if sale else people.get(party)
            if ptype not in ("customer", "supplier", "importer") or (
                not sale and ptype == "customer"
            ):
                raise ValueError("Unknown account type")
            if party not in people:
                counts["orphan_party"] += 1
                party = None
            elif ptype != people[party]:
                raise ValueError("Account type mismatch")
            rep = r.get("salesId") if sale else None
            if rep not in reps:
                counts["missing_rep"] += int(sale and valid)
                rep = None
            doc = kind + ":" + k
            row = dict(
                id=doc,
                number=code,
                day=day,
                branch=branch(r),
                kind=kind,
                party=party,
                party_type=ptype,
                status=status,
                total=total,
                discount=discount,
                shipping=shipping,
                representative=rep,
                entered=entered.astimezone(CAIRO).date(),
                voided=voided,
                revisions=revision_chain(r, entered, branch, source) if sale else [],
            )
            data["documents"].append(row)
            if sale:
                sales[k] = row
            items = records(r["items"])
            if boolean(r.get("amountOnly", False)) != (not items):
                raise ValueError("Inconsistent amount-only flag")
            line_sum = 0
            for idx, item in enumerate(items):
                qty = quantity(item["qty"])
                if qty <= 0:
                    raise ValueError("Nonpositive quantity")
                product = item.get("productId")
                if product not in products:
                    if not sale:
                        raise ValueError("Orphan purchase product")
                    product = None
                line = amount(item["lineTotal"])
                rate = number(item["unitPrice" if sale else "unitCost"])
                if rate < 0 or cents(qty * rate) != line:
                    raise ValueError("Line price times quantity mismatch")
                basis = cost(item.get("costPrice" if sale else "unitCost"))
                line_sum += line
                data["lines"].append(
                    dict(
                        id=f"{doc}:{idx}",
                        document=doc,
                        product=product,
                        name=clean(item["name"]),
                        qty=qty,
                        amount=line,
                        unit_cost=basis,
                    )
                )
                if sale and valid:
                    counts["missing_cost"] += int(basis is None)
                    counts["missing_product"] += int(not product)
            if items and line_sum - discount + shipping != total:
                raise ValueError("Document total mismatch")
            if sale and amount(r["subtotal"]) != total + discount - shipping:
                raise ValueError("Inconsistent subtotal")
            paid = 0
            for idx, p in enumerate(records(r["payments"])):
                receipt = clean(p["id"])
                ref = clean(p["receiptNumber"])
                if (kind, receipt) in receipts or (kind, ref) in receipt_numbers:
                    raise ValueError("Duplicate payment")
                receipts.add((kind, receipt))
                receipt_numbers.add((kind, ref))
                value = amount(p["amount"])
                paid += value
                when = local_day(p["date"])
                if when > cutoff:
                    raise ValueError("Receipt after snapshot")
                data["payments"].append(
                    dict(
                        id=f"{doc}:{idx}",
                        document=doc,
                        method=clean(p["method"]),
                        amount=value,
                        paid_on=when,
                        receipt_id=receipt,
                    )
                )
                if valid and sale:
                    counts["preinvoice_payments"] += int(when < day)
            if valid:
                counts["unassigned" if sale else "unassigned_purchases"] += int(not row["branch"])
                if sale:
                    counts["amount_only"] += int(not items)
                    counts["overpaid"] += int(paid > total)
                    counts["late_entry"] += int(row["entered"] > day)
    returned = Counter()
    for k, r in store("returns").items():
        if r["type"] != "refund" or amount(r["replacementValue"]) != 0:
            raise ValueError("Unsupported exchange")
        key = clean(r["invoiceId"])
        sale = sales.get(key)
        day = calendar(r["date"])
        value = amount(r["returnedValue"])
        returned[key] += value
        if day > cutoff or (
            sale
            and (
                sale["status"] in INACTIVE
                or day < sale["day"]
                or returned[key] > sale["total"]
                or r.get("invoiceNumber", sale["number"]) != sale["number"]
            )
        ):
            raise ValueError("Invalid refund linkage or value")
        # An orphan ID is rejected by the actual FK inside the transaction.
        data["events"].append(
            dict(
                id="refund:" + k,
                kind="refund",
                day=day,
                branch=branch(r),
                document="sale:" + key,
                amount=value,
            )
        )
    for k, r in store("expenses").items():
        when = timestamp(r["createdAt"])
        if when > source:
            raise ValueError("Expense after snapshot")
        data["events"].append(
            dict(
                id="expense:" + k,
                kind="expense",
                day=when.astimezone(CAIRO).date(),
                branch=branch(r),
                document=None,
                amount=amount(r["amount"]),
            )
        )
    if not any(r["status"] not in INACTIVE for r in sales.values()):
        raise ValueError("No reportable invoices")
    for group, table in [("items", "lines"), ("payments", "payments")]:
        n = sum(len(r[group]) for k in ("invoices", "supplierPurchases") for r in stores[k])
        accepted = len(data[table])
        flow[group] = dict(source=n, accepted=accepted, duplicates=n - accepted, rejected=0)
    for values in data.values():
        values.sort(key=lambda r: r["id"])
    audit = dict(
        pipeline=PIPELINE,
        counts=dict(counts),
        rows={k: len(v) for k, v in data.items()},
        stores={k: len(v) for k, v in stores.items()},
        flow=flow,
    )
    return source.isoformat(), data, audit


def ingest(path, engine=None):
    if db.DEMO:
        raise ValueError("Demo mode blocks imports")
    payload = path.read_bytes()
    return _commit(read_json(payload), hashlib.sha256(payload).hexdigest(), engine or db.engine)[0]


def import_batch(path, engine=None):
    """CLI result never includes PII, input values, queries or credentials."""
    from sqlalchemy.exc import SQLAlchemyError

    if db.DEMO:
        raise ValueError("Demo mode blocks imports")
    engine = engine or db.engine
    raw = None
    digest = None
    try:
        payload = path.read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        raw = read_json(payload)
        changed, record = _commit(raw, digest, engine)
        return dict(status="imported" if changed else "unchanged", **record)
    except (ValueError, SQLAlchemyError, OSError, RuntimeError, ArithmeticError) as exc:
        stores = raw.get("stores") if isinstance(raw, dict) else {}
        flow = {
            k: dict(source=len(rows), rejected=len(rows), accepted=0)
            for k, rows in (stores.items() if isinstance(stores, dict) else [])
            if isinstance(rows, list)
            and k
            in {
                "invoices",
                "supplierPurchases",
                "returns",
                "expenses",
                "customers",
                "suppliers",
                "products",
                "branches",
                "sales",
                "inventoryBalances",
            }
        }
        if isinstance(stores, dict):
            for group in ["items", "payments"]:
                nested = [
                    r.get(group)
                    for k in ["invoices", "supplierPurchases"]
                    for r in (stores[k] if isinstance(stores.get(k), list) else [])
                    if isinstance(r, dict)
                ]
                n = sum(len(v) for v in nested if isinstance(v, list))
                flow[group] = dict(source=n, rejected=n, accepted=0)
        return dict(
            status="rejected",
            sha256=digest,
            flow=flow,
            rows={},
            reason=str(exc)
            if type(exc) is ValueError
            and str(exc).isascii()
            and not any(c in str(exc) for c in ["'", '"'])
            else type(exc).__name__,
        )


def _commit(raw, digest, engine, *, seed_only=False):
    if db.DEMO or (db.SHOWCASE and not seed_only):
        raise ValueError("Demo mode blocks imports")
    source, data, audit = transform(raw)
    audit["sha256"] = digest
    with engine.begin() as conn:
        if conn.dialect.name == "postgresql":
            conn.execute(text("SELECT pg_advisory_xact_lock(4020678)"))
        previous = conn.execute(select(db.runs).where(db.runs.c.current)).mappings().first()
        if seed_only:
            if (
                previous
                and previous.id == digest
                and previous.audit.get("synthetic")
                and previous.audit.get("pipeline") == PIPELINE
            ):
                return False, previous.audit
            if any(
                conn.execute(select(table.c.id).limit(1)).first()
                for table in [db.runs, db.users, db.sessions, *db.facts]
            ):
                raise ValueError("Showcase requires an empty, dedicated database")
            audit["synthetic"] = True
        if previous and previous.id == digest and previous.audit.get("pipeline") == PIPELINE:
            return False, previous.audit
        if not seed_only:
            for table in reversed(db.facts):
                conn.execute(table.delete())
        for table in db.facts:
            batch = data[table.name]
            for pos in range(0, len(batch), 400):
                conn.execute(table.insert(), batch[pos : pos + 400])
            if conn.scalar(select(func.count()).select_from(table)) != len(batch):
                raise RuntimeError("Row count mismatch")
        if not seed_only:
            conn.execute(db.runs.update().values(current=False))
            conn.execute(db.runs.delete().where(db.runs.c.id == digest))
        conn.execute(
            db.runs.insert().values(
                id=digest,
                current=True,
                source_time=source,
                imported_at=datetime.now(UTC).isoformat(),
                audit=audit,
            )
        )
    return True, audit
