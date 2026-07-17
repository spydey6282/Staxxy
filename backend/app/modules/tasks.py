"""Tasks module — REST CRUD for the Tasks page."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..core.activity import log_activity
from ..core.db import get_db, rows_to_dicts

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


class TaskIn(BaseModel):
    title: str
    notes: str = ""
    due: str | None = None
    priority: str = "medium"


class TaskUpdate(BaseModel):
    title: str | None = None
    notes: str | None = None
    due: str | None = None
    priority: str | None = None
    status: str | None = None


@router.get("")
def list_tasks(status: str = "all") -> list[dict[str, Any]]:
    query = "SELECT * FROM tasks"
    params: tuple = ()
    if status in ("open", "done"):
        query += " WHERE status = ?"
        params = (status,)
    query += " ORDER BY status, CASE WHEN due IS NULL THEN 1 ELSE 0 END, due, id DESC"
    with get_db() as db:
        return rows_to_dicts(db.execute(query, params).fetchall())


@router.post("")
def create_task(task: TaskIn) -> dict[str, Any]:
    priority = task.priority if task.priority in ("low", "medium", "high") else "medium"
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO tasks(title, notes, due, priority) VALUES (?, ?, ?, ?)",
            (task.title, task.notes, task.due, priority),
        )
        row = db.execute("SELECT * FROM tasks WHERE id = ?", (cur.lastrowid,)).fetchone()
    log_activity("task", f"Created task: {task.title}", {"id": cur.lastrowid})
    return dict(row)


@router.patch("/{task_id}")
def update_task(task_id: int, patch: TaskUpdate) -> dict[str, Any]:
    fields = patch.model_dump(exclude_none=True)
    if fields.get("priority") not in (None, "low", "medium", "high"):
        fields.pop("priority")
    if fields.get("status") not in (None, "open", "done"):
        fields.pop("status")
    if not fields:
        raise HTTPException(400, "Nothing to update")
    sets = ", ".join(f"{k} = ?" for k in fields)
    if fields.get("status") == "done":
        sets += ", completed_at = datetime('now')"
    elif fields.get("status") == "open":
        sets += ", completed_at = NULL"
    with get_db() as db:
        cur = db.execute(f"UPDATE tasks SET {sets} WHERE id = ?", (*fields.values(), task_id))
        if cur.rowcount == 0:
            raise HTTPException(404, "Task not found")
        row = db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if fields.get("status") == "done":
        log_activity("task", f"Completed task: {row['title']}", {"id": task_id})
    return dict(row)


@router.delete("/{task_id}")
def delete_task(task_id: int) -> dict[str, bool]:
    with get_db() as db:
        cur = db.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        if cur.rowcount == 0:
            raise HTTPException(404, "Task not found")
    return {"ok": True}
