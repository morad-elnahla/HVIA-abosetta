"""The hosted entry point must never fall back to an operator database."""

from runpy import run_module

import pytest


@pytest.mark.parametrize(
    ("mode", "env", "url"),
    [
        ("private", "production", "sqlite://"),
        ("demo", "production", "sqlite://"),
        ("showcase", "development", "sqlite://"),
        ("showcase", "production", ""),
    ],
)
def test_vercel_rejects_unsafe_environment(monkeypatch, mode, env, url):
    monkeypatch.setenv("APP_MODE", mode)
    monkeypatch.setenv("APP_ENV", env)
    monkeypatch.setenv("DATABASE_URL", url)
    with pytest.raises(RuntimeError, match="dedicated production showcase"):
        run_module("api.index")
