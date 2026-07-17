"""Memory store — CRUD over the memories table."""
from __future__ import annotations

from typing import Any

from ..core.activity import log_activity
from ..core.db import get_db, rows_to_dicts
from .embeddings import embed_text

VALID_CATEGORIES = {"identity", "preference", "project", "goal", "habit", "fact", "correction"}


async def add_memory(
    content: str,
    category: str = "fact",
    importance: int = 3,
    source: str = "chat",
) -> dict[str, Any]:
    if category not in VALID_CATEGORIES:
        category = "fact"
    importance = max(1, min(5, int(importance)))
    # Small models sometimes leave JSON escapes in tool arguments.
    content = content.replace("\\'", "'").replace('\\"', '"').strip()
    embedding = await embed_text(content)
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO memories(category, content, importance, source, embedding) "
            "VALUES (?, ?, ?, ?, ?)",
            (category, content, importance, source, embedding),
        )
        row = db.execute(
            "SELECT id, category, content, importance, pinned, source, created_at, updated_at "
            "FROM memories WHERE id = ?",
            (cur.lastrowid,),
        ).fetchone()
    log_activity("memory", f"Remembered: {content[:80]}", {"category": category})
    return dict(row)


def list_memories(category: str | None = None) -> list[dict[str, Any]]:
    query = (
        "SELECT id, category, content, importance, pinned, source, created_at, updated_at "
        "FROM memories"
    )
    params: tuple = ()
    if category and category in VALID_CATEGORIES:
        query += " WHERE category = ?"
        params = (category,)
    query += " ORDER BY pinned DESC, importance DESC, id DESC"
    with get_db() as db:
        return rows_to_dicts(db.execute(query, params).fetchall())


async def update_memory(memory_id: int, **fields: Any) -> dict[str, Any] | None:
    allowed = {"content", "category", "importance", "pinned"}
    updates = {k: v for k, v in fields.items() if k in allowed and v is not None}
    if not updates:
        return None
    if "content" in updates:
        updates_embedding = await embed_text(updates["content"])
    else:
        updates_embedding = ...  # sentinel: don't touch
    with get_db() as db:
        sets = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values())
        if updates_embedding is not ...:
            sets += ", embedding = ?"
            values.append(updates_embedding)
        sets += ", updated_at = datetime('now')"
        db.execute(f"UPDATE memories SET {sets} WHERE id = ?", (*values, memory_id))
        row = db.execute(
            "SELECT id, category, content, importance, pinned, source, created_at, updated_at "
            "FROM memories WHERE id = ?",
            (memory_id,),
        ).fetchone()
    return dict(row) if row else None


def forget_memory(memory_id: int) -> bool:
    with get_db() as db:
        row = db.execute("SELECT content FROM memories WHERE id = ?", (memory_id,)).fetchone()
        if row is None:
            return False
        db.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
    log_activity("memory", f"Forgot: {row['content'][:80]}")
    return True


def all_memory_contents() -> list[str]:
    with get_db() as db:
        return [r["content"] for r in db.execute("SELECT content FROM memories")]
