"""ASGI entry point for the public, synthetic-only deployment."""

import os
import ssl


def _load_app():
    if (
        os.getenv("APP_MODE") != "showcase"
        or os.getenv("APP_ENV") != "production"
        or not os.getenv("DATABASE_URL")
    ):
        raise RuntimeError("A dedicated production showcase database is required")

    os.environ.setdefault("PGSSLROOTCERT", ssl.get_default_verify_paths().cafile or "system")
    from server.main import app

    return app


app = _load_app()
