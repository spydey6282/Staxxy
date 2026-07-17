"""Notes module — REST CRUD for the Notes page."""
from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..core.activity import log_activity
from ..core.db import get_db, rows_to_dicts

router = APIRouter(prefix="/api/notes", tags=["notes"])


class NoteIn(BaseModel):
    title: str = "Untitled"
    body: str = ""
    tags: list[str] = []


class NoteUpdate(BaseModel):
    title: str | None = None
    body: str | None = None
    tags: list[str] | None = None
    pinned: bool | None = None


def _parse(row: dict[str, Any]) -> dict[str, Any]:
    row["tags"] = json.loads(row.get("tags") or "[]")
    return row


@router.get("")
def list_notes() -> list[dict[str, Any]]:
    with get_db() as db:
        rows = rows_to_dicts(
            db.execute("SELECT * FROM notes ORDER BY pinned DESC, updated_at DESC").fetchall()
        )
    return [_parse(r) for r in rows]


@router.post("")
def create_note(note: NoteIn) -> dict[str, Any]:
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO notes(title, body, tags) VALUES (?, ?, ?)",
            (note.title, note.body, json.dumps(note.tags)),
        )
        row = db.execute("SELECT * FROM notes WHERE id = ?", (cur.lastrowid,)).fetchone()
    log_activity("note", f"Created note: {note.title}", {"id": cur.lastrowid})
    return _parse(dict(row))


@router.patch("/{note_id}")
def update_note(note_id: int, patch: NoteUpdate) -> dict[str, Any]:
    fields = patch.model_dump(exclude_none=True)
    if not fields:
        raise HTTPException(400, "Nothing to update")
    if "tags" in fields:
        fields["tags"] = json.dumps(fields["tags"])
    if "pinned" in fields:
        fields["pinned"] = 1 if fields["pinned"] else 0
    sets = ", ".join(f"{k} = ?" for k in fields) + ", updated_at = datetime('now')"
    with get_db() as db:
        cur = db.execute(f"UPDATE notes SET {sets} WHERE id = ?", (*fields.values(), note_id))
        if cur.rowcount == 0:
            raise HTTPException(404, "Note not found")
        row = db.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
    return _parse(dict(row))


@router.delete("/{note_id}")
def delete_note(note_id: int) -> dict[str, bool]:
    with get_db() as db:
        cur = db.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        if cur.rowcount == 0:
            raise HTTPException(404, "Note not found")
    return {"ok": True}
