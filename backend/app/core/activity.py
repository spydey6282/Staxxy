"""Activity log — every meaningful action Staxxy takes gets recorded here.

Part of the Bible's security model: transparency about what the assistant did.
"""
from __future__ import annotations

from typing import Any

from .db import dumps, get_db


def log_activity(kind: str, summary: str, detail: dict[str, Any] | None = None) -> None:
    with get_db() as db:
        db.execute(
            "INSERT INTO activity(kind, summary, detail) VALUES (?, ?, ?)",
            (kind, summary, dumps(detail) if detail else None),
        )


def recent_activity(limit: int = 30, kind: str | None = None) -> list[dict[str, Any]]:
    query = "SELECT id, kind, summary, detail, created_at FROM activity"
    params: tuple = ()
    if kind:
        query += " WHERE kind = ?"
        params = (kind,)
    query += " ORDER BY id DESC LIMIT ?"
    with get_db() as db:
        rows = db.execute(query, (*params, limit)).fetchall()
    return [dict(r) for r in rows]
