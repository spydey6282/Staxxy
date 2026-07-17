"""Dashboard module — greeting data, stats, activity feed, morning briefing."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter

from ..ai.providers.base import ProviderError
from ..ai.router import active_model, active_provider
from ..core.activity import recent_activity
from ..core.db import get_db, rows_to_dicts
from ..core.settings_store import get_setting
from ..memory.store import list_memories

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("")
def dashboard() -> dict[str, Any]:
    now = datetime.now()
    hour = now.hour
    if hour < 5:
        part = "night"
    elif hour < 12:
        part = "morning"
    elif hour < 18:
        part = "afternoon"
    else:
        part = "evening"

    with get_db() as db:
        open_tasks = rows_to_dicts(
            db.execute(
                "SELECT id, title, due, priority FROM tasks WHERE status = 'open' "
                "ORDER BY CASE WHEN due IS NULL THEN 1 ELSE 0 END, due LIMIT 8"
            ).fetchall()
        )
        recent_notes = rows_to_dicts(
            db.execute(
                "SELECT id, title, updated_at FROM notes ORDER BY updated_at DESC LIMIT 5"
            ).fetchall()
        )
        counts = db.execute(
            "SELECT "
            "(SELECT COUNT(*) FROM tasks WHERE status='open') AS open_tasks, "
            "(SELECT COUNT(*) FROM notes) AS notes, "
            "(SELECT COUNT(*) FROM memories) AS memories, "
            "(SELECT COUNT(*) FROM conversations) AS conversations"
        ).fetchone()

    return {
        "user_name": get_setting("user_name"),
        "day_part": part,
        "date": now.strftime("%A, %B %d"),
        "tasks": open_tasks,
        "notes": recent_notes,
        "counts": dict(counts),
        "activity": recent_activity(15),
    }


@router.post("/briefing")
async def briefing() -> dict[str, Any]:
    """LLM-composed morning briefing. Honest error if the brain is down."""
    now = datetime.now()
    with get_db() as db:
        tasks = rows_to_dicts(
            db.execute(
                "SELECT title, due, priority FROM tasks WHERE status = 'open' "
                "ORDER BY CASE WHEN due IS NULL THEN 1 ELSE 0 END, due LIMIT 12"
            ).fetchall()
        )
    goals = [m["content"] for m in list_memories("goal")[:5]]
    projects = [m["content"] for m in list_memories("project")[:5]]
    user = get_setting("user_name")

    task_lines = (
        "\n".join(
            f"- {t['title']}" + (f" (due {t['due']})" if t["due"] else "")
            for t in tasks
        )
        or "(no open tasks)"
    )
    context = (
        f"Today is {now.strftime('%A, %B %d, %Y')}, current time {now.strftime('%I:%M %p')}.\n"
        f"Open tasks:\n{task_lines}\n"
        f"Known goals: {'; '.join(goals) or '(none)'}\n"
        f"Known projects: {'; '.join(projects) or '(none)'}"
    )
    prompt = (
        f"You are Staxxy, {user}'s friendly AI companion. Compose a short spoken-style "
        f"briefing (4-7 sentences, no markdown, no lists). Greet {user} for this time of day, "
        "mention the date, summarize what's on the plate (especially anything due soon), tie in a goal "
        "or project if relevant, and end with one encouraging line. Be warm and a little playful."
    )
    try:
        text = await active_provider().complete(
            [
                {"role": "system", "content": prompt},
                {"role": "user", "content": context},
            ],
            active_model(),
        )
        return {"ok": True, "briefing": text.strip()}
    except ProviderError as e:
        return {"ok": False, "error": e.honest_message()}
