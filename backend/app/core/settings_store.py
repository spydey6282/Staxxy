"""Settings stored in SQLite with config defaults as fallback."""
from __future__ import annotations

from .config import DEFAULTS
from .db import get_db


def get_setting(key: str) -> str:
    with get_db() as db:
        row = db.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    if row is not None:
        return row["value"]
    return DEFAULTS.get(key, "")


def get_all_settings() -> dict[str, str]:
    merged = dict(DEFAULTS)
    with get_db() as db:
        for row in db.execute("SELECT key, value FROM settings"):
            merged[row["key"]] = row["value"]
    return merged


def set_setting(key: str, value: str) -> None:
    with get_db() as db:
        db.execute(
            "INSERT INTO settings(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
