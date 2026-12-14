import argparse
import getpass
import hashlib
import os
import secrets
from pathlib import Path

from argon2 import PasswordHasher
from sqlalchemy import select

from . import db, demo
from .etl import PIPELINE, import_batch, ingest


def admin(password):
    if db.DEMO:
        raise ValueError("Tour has no accounts")
    if len(password) < 14 or len(password) > 256:
        raise ValueError("Use 14 to 256 characters")
    with db.engine.begin() as c:
        if db.SHOWCASE:
            demo.require_seed(c)
            if c.execute(select(db.users.c.id).limit(1)).first():
                raise ValueError("Showcase already has an account")
        c.execute(db.sessions.delete())
        c.execute(db.users.delete())
        c.execute(db.users.insert().values(id="admin", password=PasswordHasher().hash(password)))


def bootstrap():
    if db.PROD or db.DEMO or db.SHOWCASE or db.engine.dialect.name != "sqlite":
        raise RuntimeError("Local private SQLite only")
    with db.engine.connect() as c:
        existing = c.scalar(select(db.users.c.id))
        loaded = c.execute(select(db.runs).where(db.runs.c.current)).mappings().first()
    if not existing:
        pwd = secrets.token_urlsafe(20)
        path = db.ROOT / "private" / "local-password.txt"
        path.parent.mkdir(exist_ok=True)
        path.write_text(pwd, encoding="utf8")
        admin(pwd)
        print("Created admin. See private/local-password.txt")
    inputs = list(db.ROOT.glob("AboSetta*.json"))
    if loaded and loaded.audit.get("pipeline") != PIPELINE:
        if len(inputs) != 1 or hashlib.sha256(inputs[0].read_bytes()).hexdigest() != loaded.id:
            raise RuntimeError(
                "Analytics upgrade requires the original backup or a deliberate CLI import"
            )
    if (not loaded or loaded.audit.get("pipeline") != PIPELINE) and len(inputs) == 1:
        print("Imported" if ingest(inputs[0]) else "Snapshot unchanged")


def showcase():
    if not db.SHOWCASE:
        raise ValueError("Set APP_MODE=showcase and choose a dedicated database")
    print("Synthetic data loaded" if demo.seed(db.engine) else "Synthetic data unchanged")
    with db.engine.connect() as c:
        if c.scalar(select(db.users.c.id)):
            print("Existing account retained")
            return
    if db.engine.dialect.name == "sqlite":
        path = db.ROOT / "private" / "showcase-password.txt"
        path.parent.mkdir(exist_ok=True)
        if not path.exists():
            with path.open("x", encoding="utf8") as f:
                f.write(secrets.token_urlsafe(24))
        admin(path.read_text(encoding="utf8").strip())
        print("Sign in as admin using private/showcase-password.txt")
    else:
        admin(
            os.getenv("ADMIN_PASSWORD")
            or getpass.getpass("New showcase password (14–256 characters): ")
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["admin", "bootstrap", "import", "showcase"])
    p.add_argument("path", nargs="?", type=Path)
    a = p.parse_args()
    if a.command == "bootstrap":
        bootstrap()
    elif a.command == "showcase":
        showcase()
    elif a.command == "admin":
        admin(os.getenv("ADMIN_PASSWORD") or getpass.getpass("New admin password: "))
    elif db.SHOWCASE:
        p.error("File imports are disabled in showcase mode")
    elif not a.path:
        p.error("Specify the private backup path")
    else:
        import json

        result = import_batch(a.path)
        print(json.dumps(result, ensure_ascii=True, sort_keys=True))
        if result["status"] == "rejected":
            raise SystemExit(1)
