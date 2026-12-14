"""python -m audit.run <backup>. Uses a disposable local database and the real protected API."""

import argparse
import json
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from server import db, demo
from server.cli import admin
from server.etl import ingest
from server.main import app

from .profile import load, profile
from .reference import validate


def save(path, data):
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False, default=str, sort_keys=True),
        encoding="utf-8",
    )


def run(path, out):
    if db.PROD or db.DEMO or db.SHOWCASE:
        raise RuntimeError("Use private offline mode")
    out.mkdir(parents=True, exist_ok=True)
    report = profile(path)
    save(out / "profile.json", report)
    with TemporaryDirectory() as temp:
        engine = db.connect("sqlite:///" + str(Path(temp) / "verify.db"))
        try:
            with patch.object(db, "engine", engine):
                db.meta.create_all(engine)
                if not ingest(path) or ingest(path):
                    raise AssertionError("Import idempotency")
                pwd = secrets.token_urlsafe(24)
                admin(pwd)
                with TestClient(app) as client:
                    client.post(
                        "/api/login",
                        headers={"x-abo-setta": "1"},
                        json={"username": "admin", "password": pwd},
                    ).raise_for_status()
                    result = validate(client, load(path)["stores"])
                    quality = client.get("/api/views/quality").json()
                    if report["sha256"] != quality["sha256"]:
                        raise AssertionError("Source changed")
                    quality.pop("imported")
                    save(out / "lineage.json", quality)
                    save(out / "validation.json", result)
                    print(
                        "Reconciled",
                        sum(v["checks"] for v in result.values()),
                        "aggregate checks plus daily and product checks across",
                        len(result),
                        "windows.",
                    )
        finally:
            engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("path", type=Path, nargs="?")
    group.add_argument("--synthetic", action="store_true")
    args = parser.parse_args()
    if args.synthetic:
        with TemporaryDirectory() as folder, patch.object(db, "SHOWCASE", False):
            sample = Path(folder) / "synthetic.json"
            sample.write_bytes(demo.payload())
            run(sample, db.ROOT / "private" / "synthetic-audit")
    else:
        run(args.path, db.ROOT / "private" / "audit")
