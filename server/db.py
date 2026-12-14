import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Date,
    ForeignKey,
    Index,
    MetaData,
    Numeric,
    String,
    Table,
    create_engine,
    event,
)
from sqlalchemy import Column as C
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
PROD = os.getenv("APP_ENV") == "production"
MODE = os.getenv("APP_MODE", "private")
if MODE not in {"private", "demo", "showcase"}:
    raise RuntimeError("Unknown APP_MODE")
DEMO = MODE == "demo"
SHOWCASE = MODE == "showcase"


def connect(url):
    uri = make_url(url)
    if uri.get_backend_name() in ("postgres", "postgresql"):
        uri = uri.set(drivername="postgresql+psycopg")
        if PROD and uri.query.get("sslmode") not in ("require", "verify-full", "verify-ca"):
            raise RuntimeError("Production requires a TLS database URL")
        return create_engine(
            uri,
            poolclass=NullPool,
            hide_parameters=True,
            connect_args={"prepare_threshold": None, "connect_timeout": 10},
            isolation_level="REPEATABLE READ",
        )
    if PROD or uri.get_backend_name() != "sqlite":
        raise RuntimeError("PostgreSQL is required in production")
    engine = create_engine(uri, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def init_sqlite(conn, _):
        conn.isolation_level = None
        conn.execute("PRAGMA foreign_keys=ON")

    @event.listens_for(engine, "begin")
    def begin(conn):
        conn.exec_driver_sql("BEGIN")

    return engine


# The public tour does not connect to the operator's database.
engine = (
    create_engine("sqlite://")
    if DEMO
    else connect(
        os.getenv("DATABASE_URL")
        or f"sqlite:///{ROOT / ('showcase.db' if SHOWCASE else 'local.db')}"
    )
)
meta = MetaData()


def model(name, *cols):
    return Table(name, meta, C("id", String, primary_key=True), *cols)


def field(name, kind=String):
    return C(name, kind, nullable=False)


def ref(key, table, optional=False):
    return C(key, String, ForeignKey(table + ".id"), nullable=optional, index=True)


users = model("accounts", field("password"))
sessions = model("sessions", ref("username", "accounts"), field("expires", BigInteger))
runs = model(
    "imports",
    field("source_time"),
    field("imported_at"),
    field("audit", JSON),
    field("current", Boolean),
)
branches = model("branches", field("name"))
parties = model("parties", field("name"), field("kind"))
products = model(
    "products",
    field("name"),
    field("sku"),
    field("tracked", Boolean),
    C("unit_cost", BigInteger),
    field("threshold", Numeric(18, 4)),
)
balances = model(
    "balances", ref("product", "products"), field("location"), field("qty", Numeric(18, 4))
)
representatives = model("representatives", field("name"))
documents = model(
    "documents",
    field("kind"),
    field("number"),
    C("day", Date, nullable=False, index=True),
    ref("branch", "branches", True),
    ref("party", "parties", True),
    field("party_type"),
    ref("representative", "representatives", True),
    C("entered", Date),
    C("voided", Date),
    C("revisions", JSON),
    C("shipping", BigInteger),
    field("status"),
    field("total", BigInteger),
    field("discount", BigInteger),
)
lines = model(
    "lines",
    ref("document", "documents"),
    ref("product", "products", True),
    C("unit_cost", BigInteger),
    field("name"),
    field("qty", Numeric(18, 4)),
    field("amount", BigInteger),
)
payments = model(
    "payments",
    ref("document", "documents"),
    field("method"),
    field("amount", BigInteger),
    C("receipt_id", String),
    C("paid_on", Date, index=True),
)
events = model(
    "events",
    field("kind"),
    field("day", Date),
    ref("branch", "branches", True),
    ref("document", "documents", True),
    field("amount", BigInteger),
)

Index("ix_doc_filter", documents.c.kind, documents.c.day, documents.c.branch)
Index("uq_doc_number", documents.c.kind, documents.c.number, unique=True)
Index("uq_balance_location", balances.c.product, balances.c.location, unique=True)
Index("ix_event_day", events.c.kind, events.c.day)
facts = [representatives, branches, parties, products, balances, documents, lines, payments, events]
