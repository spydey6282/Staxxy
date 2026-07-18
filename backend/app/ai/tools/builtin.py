"""Built-in tools: tasks, notes, memory. Registered on import."""
from __future__ import annotations

import json

from ...core.activity import log_activity
from ...core.db import get_db, rows_to_dicts
from ...memory.store import add_memory, forget_memory, list_memories
from .registry import registry


# ---------- Tasks ----------

@registry.register(
    "create_task",
    "Create a to-do task. ONLY use when Spydeyy explicitly asks — e.g. 'create a task', "
    "'remind me to', 'add to my tasks', 'schedule', 'set a reminder'. NEVER create tasks "
    "from normal conversation, questions, or things Spydeyy merely mentions.",
    {
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": "Short task title"},
            "notes": {"type": "string", "description": "Optional extra details"},
            "due": {
                "type": "string",
                "description": "Optional due date/time in ISO format, e.g. 2026-07-18 or 2026-07-18T15:00",
            },
            "priority": {"type": "string", "enum": ["low", "medium", "high"]},
        },
        "required": ["title"],
    },
)
async def create_task(
    title: str, notes: str = "", due: str | None = None, priority: str = "medium"
) -> str:
    if priority not in ("low", "medium", "high"):
        priority = "medium"
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO tasks(title, notes, due, priority) VALUES (?, ?, ?, ?)",
            (title, notes, due, priority),
        )
        task_id = cur.lastrowid
    log_activity("task", f"Created task: {title}", {"id": task_id, "due": due})
    return json.dumps({"ok": True, "task_id": task_id, "title": title, "due": due})


@registry.register(
    "list_tasks",
    "List Spydeyy's tasks. Use to check what's on their plate before answering questions about their day or workload.",
    {
        "type": "object",
        "properties": {
            "status": {"type": "string", "enum": ["open", "done", "all"]},
        },
    },
)
async def list_tasks(status: str = "open") -> str:
    query = "SELECT id, title, notes, due, priority, status FROM tasks"
    params: tuple = ()
    if status in ("open", "done"):
        query += " WHERE status = ?"
        params = (status,)
    query += " ORDER BY CASE WHEN due IS NULL THEN 1 ELSE 0 END, due, id DESC LIMIT 50"
    with get_db() as db:
        rows = rows_to_dicts(db.execute(query, params).fetchall())
    return json.dumps({"tasks": rows})


@registry.register(
    "complete_task",
    "Mark a task as done. Use list_tasks first if you need the task id.",
    {
        "type": "object",
        "properties": {"task_id": {"type": "integer"}},
        "required": ["task_id"],
    },
)
async def complete_task(task_id: int) -> str:
    with get_db() as db:
        row = db.execute("SELECT title FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            return json.dumps({"ok": False, "error": f"No task with id {task_id}"})
        db.execute(
            "UPDATE tasks SET status = 'done', completed_at = datetime('now') WHERE id = ?",
            (task_id,),
        )
    log_activity("task", f"Completed task: {row['title']}", {"id": task_id})
    return json.dumps({"ok": True, "task_id": task_id})


# ---------- Notes ----------

@registry.register(
    "create_note",
    "Save a note for Spydeyy (ideas, snippets, things to keep). Body supports markdown.",
    {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "body": {"type": "string", "description": "Markdown content"},
        },
        "required": ["title", "body"],
    },
)
async def create_note(title: str, body: str) -> str:
    with get_db() as db:
        cur = db.execute("INSERT INTO notes(title, body) VALUES (?, ?)", (title, body))
        note_id = cur.lastrowid
    log_activity("note", f"Created note: {title}", {"id": note_id})
    return json.dumps({"ok": True, "note_id": note_id, "title": title})


# ---------- Memory ----------

@registry.register(
    "save_memory",
    "Save an important fact about Spydeyy to long-term memory (preferences, projects, goals, habits, corrections). Use when they share something worth remembering or explicitly ask you to remember.",
    {
        "type": "object",
        "properties": {
            "content": {"type": "string", "description": "One self-contained sentence"},
            "category": {
                "type": "string",
                "enum": ["identity", "preference", "project", "goal", "habit", "fact", "correction"],
            },
            "importance": {"type": "integer", "description": "1 (minor) to 5 (critical)"},
        },
        "required": ["content"],
    },
)
async def save_memory(content: str, category: str = "fact", importance: int = 3) -> str:
    mem = await add_memory(content, category, importance, source="chat")
    return json.dumps({"ok": True, "memory_id": mem["id"]})


@registry.register(
    "forget_memory",
    "Delete a memory when Spydeyy asks you to forget something. Use search via list first if unsure of the id.",
    {
        "type": "object",
        "properties": {"memory_id": {"type": "integer"}},
        "required": ["memory_id"],
    },
)
async def forget_memory_tool(memory_id: int) -> str:
    ok = forget_memory(memory_id)
    return json.dumps({"ok": ok})


@registry.register(
    "list_memories",
    "Browse your long-term memories about Spydeyy, optionally filtered by category. Useful to find a memory id before forgetting, or to review what you know.",
    {
        "type": "object",
        "properties": {
            "category": {
                "type": "string",
                "enum": ["identity", "preference", "project", "goal", "habit", "fact", "correction"],
            },
        },
    },
)
async def list_memories_tool(category: str | None = None) -> str:
    return json.dumps({"memories": list_memories(category)})
