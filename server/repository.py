"""One read-only in-memory generation per process for this small warehouse."""

from collections import defaultdict
from threading import Lock

from sqlalchemy import func, select

from . import db


def current(conn):
    return conn.execute(select(db.runs).where(db.runs.c.current)).mappings().first()


def read(conn, table):
    return conn.execute(select(table).order_by(table.c.id)).mappings().all()


def grouped(rows, key):
    index = defaultdict(list)
    for r in rows:
        index[r[key]].append(r)
    return index


class Groups(dict):
    # Missing lookups do not mutate a snapshot shared by multiple requests.
    def __missing__(self, key):
        return ()


def indexed(conn, table, key):
    return Groups((k, tuple(v)) for k, v in grouped(read(conn, table), key).items())


class Snapshot:
    def __init__(self, conn, run=None):
        self.run = run or current(conn)
        self.branches = {r.id: r.name for r in read(conn, db.branches)}
        self.branches["unknown"] = "غير محدد"
        self.parties = {r.id: r for r in read(conn, db.parties)}
        self.reps = {r.id: r.name for r in read(conn, db.representatives)}
        self.documents = read(conn, db.documents)
        self.active = [d for d in self.documents if d.status not in ("cancelled", "draft")]
        self.sales = [d for d in self.active if d.kind == "sale"]
        self.lines = indexed(conn, db.lines, "document")
        self.payments = indexed(conn, db.payments, "document")
        paid = db.payments.c
        self.receipts = dict(
            conn.execute(select(paid.document, func.sum(paid.amount)).group_by(paid.document)).all()
        )
        self.events = read(conn, db.events)
        self.products = read(conn, db.products)
        self.balances = indexed(conn, db.balances, "product")
        # Allow access to expenses and purchases outside the active sales span.
        days = [r.day for r in self.documents + self.events] + [
            p.paid_on for group in self.payments.values() for p in group if p.paid_on
        ]
        self.first = min(days)
        self.last = max(days)
        self.sales_first = min(d.day for d in self.sales)

    def paid(self, d):
        return int(self.receipts.get(d.id, 0))


_lock = Lock()
_cached = None


def snapshot(engine):
    global _cached
    with engine.connect() as conn:
        run = current(conn)
        if not run:
            return None
        generation = (engine, run.id, run.imported_at)
        with _lock:
            if _cached is None or _cached[0] != generation:
                _cached = (generation, Snapshot(conn, run))
            return _cached[1]
