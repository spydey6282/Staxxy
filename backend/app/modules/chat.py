"""Chat module — conversation CRUD + the streaming chat orchestration."""
from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import APIRouter, HTTPException

from ..ai.extraction import extract_memories
from ..ai.personality import build_system_prompt
from ..ai.providers.base import ProviderError
from ..ai.router import active_model, active_provider
from ..ai.tools.registry import registry
from ..core import confirmations
from ..core.activity import log_activity
from ..core.db import dumps, get_db, rows_to_dicts
from ..core.events import hub
from ..core.settings_store import get_setting
from ..memory.search import memories_block_for_prompt

router = APIRouter(prefix="/api/conversations", tags=["chat"])

MAX_TOOL_ROUNDS = 5
HISTORY_LIMIT = 30


# ---------- REST: conversation CRUD ----------

@router.get("")
def list_conversations() -> list[dict[str, Any]]:
    with get_db() as db:
        return rows_to_dicts(
            db.execute(
                "SELECT id, title, created_at, updated_at FROM conversations "
                "ORDER BY updated_at DESC"
            ).fetchall()
        )


@router.post("")
def create_conversation() -> dict[str, Any]:
    with get_db() as db:
        cur = db.execute("INSERT INTO conversations DEFAULT VALUES")
        row = db.execute(
            "SELECT id, title, created_at, updated_at FROM conversations WHERE id = ?",
            (cur.lastrowid,),
        ).fetchone()
    return dict(row)


@router.get("/{conversation_id}/messages")
def get_messages(conversation_id: int) -> list[dict[str, Any]]:
    with get_db() as db:
        rows = db.execute(
            "SELECT id, role, content, meta, created_at FROM messages "
            "WHERE conversation_id = ? AND role IN ('user','assistant') ORDER BY id",
            (conversation_id,),
        ).fetchall()
    return rows_to_dicts(rows)


@router.delete("/{conversation_id}")
def delete_conversation(conversation_id: int) -> dict[str, bool]:
    with get_db() as db:
        cur = db.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
        if cur.rowcount == 0:
            raise HTTPException(404, "Conversation not found")
    return {"ok": True}


# ---------- Chat orchestration (called from the WebSocket handler) ----------

def _save_message(conversation_id: int, role: str, content: str, meta: dict | None = None) -> int:
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO messages(conversation_id, role, content, meta) VALUES (?, ?, ?, ?)",
            (conversation_id, role, content, dumps(meta) if meta else None),
        )
        db.execute(
            "UPDATE conversations SET updated_at = datetime('now') WHERE id = ?",
            (conversation_id,),
        )
        return cur.lastrowid


def _load_history(conversation_id: int) -> list[dict[str, str]]:
    with get_db() as db:
        rows = db.execute(
            "SELECT role, content FROM messages "
            "WHERE conversation_id = ? AND role IN ('user','assistant') AND content != '' "
            "ORDER BY id DESC LIMIT ?",
            (conversation_id, HISTORY_LIMIT),
        ).fetchall()
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


def _tasks_block() -> str:
    with get_db() as db:
        rows = db.execute(
            "SELECT title, due, priority FROM tasks WHERE status = 'open' "
            "ORDER BY CASE WHEN due IS NULL THEN 1 ELSE 0 END, due LIMIT 10"
        ).fetchall()
    if not rows:
        return ""
    return "\n".join(
        f"- {r['title']}" + (f" (due {r['due']})" if r["due"] else "") + f" [{r['priority']}]"
        for r in rows
    )


async def _maybe_title(conversation_id: int, user_text: str) -> None:
    """Give new conversations a title from the first message (best-effort)."""
    with get_db() as db:
        row = db.execute(
            "SELECT title FROM conversations WHERE id = ?", (conversation_id,)
        ).fetchone()
    if row is None or row["title"] != "New conversation":
        return
    title = user_text.strip().replace("\n", " ")[:48] or "New conversation"
    with get_db() as db:
        db.execute("UPDATE conversations SET title = ? WHERE id = ?", (title, conversation_id))
    await hub.broadcast("conversation_updated", {"id": conversation_id, "title": title})


async def _gate_tool_call(conversation_id: int, call: Any) -> tuple[bool, str]:
    """Confirmation gate. Returns (approved, denial_result_if_not_approved)."""
    tool = registry.get(call.name)
    tier = tool.confirm if tool else "no"
    needs_confirm = tier == "always" or (
        tier == "risky" and get_setting("pc_confirm_risky") == "true"
    )
    if not needs_confirm:
        return True, ""

    from .pc import describe_action  # local import — pc imports registry at module level

    summary = describe_action(call.name, call.arguments)
    approved, reason = await confirmations.request_confirmation(
        call.name, call.arguments, summary, conversation_id
    )
    if approved:
        return True, ""
    if reason == "timeout":
        log_activity("pc", f"Timed out (no decision): {summary}")
        return False, json.dumps(
            {
                "ok": False,
                "timed_out": True,
                "message": "No decision within 2 minutes; treated as declined. "
                "Do not retry unless Spydeyy asks again.",
            }
        )
    log_activity("pc", f"Declined: {summary}")
    return False, json.dumps(
        {
            "ok": False,
            "denied_by_user": True,
            "message": "Spydeyy declined this action. Do not retry; acknowledge and move on.",
        }
    )


_conv_locks: dict[int, asyncio.Lock] = {}


async def run_chat_turn(conversation_id: int, user_text: str) -> None:
    """Task-spawned entry: serializes turns per conversation."""
    lock = _conv_locks.setdefault(conversation_id, asyncio.Lock())
    async with lock:
        await handle_chat_message(conversation_id, user_text)


async def handle_chat_message(conversation_id: int, user_text: str) -> None:
    """Full chat turn: prompt build -> stream -> tool loop -> save -> extract."""
    _save_message(conversation_id, "user", user_text)
    await _maybe_title(conversation_id, user_text)
    await hub.broadcast("agent_state", {"state": "thinking"})

    user_name = get_setting("user_name")
    memories = await memories_block_for_prompt(user_text)
    system = build_system_prompt(user_name, memories, _tasks_block())

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system},
        *_load_history(conversation_id),
    ]

    provider = active_provider()
    model = active_model()
    full_text = ""
    tool_meta: list[dict[str, Any]] = []

    try:
        for _round in range(MAX_TOOL_ROUNDS + 1):
            pending_tools = []
            async for chunk in provider.chat_stream(messages, model, registry.schemas()):
                if chunk.text:
                    full_text += chunk.text
                    await hub.broadcast(
                        "chat_token",
                        {"conversation_id": conversation_id, "token": chunk.text},
                    )
                pending_tools.extend(chunk.tool_calls)

            if not pending_tools:
                break

            # Execute tools, append results, loop for the follow-up reply.
            assistant_turn: dict[str, Any] = {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "function": {"name": t.name, "arguments": t.arguments},
                        "id": t.id,
                        "meta": t.meta,
                    }
                    for t in pending_tools
                ],
            }
            messages.append(assistant_turn)
            for call in pending_tools:
                approved, result = await _gate_tool_call(conversation_id, call)
                if approved:
                    await hub.broadcast(
                        "tool_call",
                        {"conversation_id": conversation_id, "name": call.name},
                    )
                    result = await registry.execute(call.name, call.arguments)
                tool_meta.append(
                    {"name": call.name, "arguments": call.arguments, "result": result}
                )
                messages.append(
                    {"role": "tool", "content": result, "tool_call_id": call.id or call.name}
                )
    except ProviderError as e:
        full_text = (full_text + "\n\n" if full_text else "") + e.honest_message()
        await hub.broadcast(
            "chat_token", {"conversation_id": conversation_id, "token": e.honest_message()}
        )

    full_text = full_text.strip() or "(I had nothing to say — that's odd. Try again?)"
    message_id = _save_message(
        conversation_id,
        "assistant",
        full_text,
        {"model": model, "tools": tool_meta} if tool_meta else {"model": model},
    )
    await hub.broadcast(
        "chat_done",
        {
            "conversation_id": conversation_id,
            "message_id": message_id,
            "content": full_text,
            "auto_speak": get_setting("auto_speak") == "true",
        },
    )
    await hub.broadcast("agent_state", {"state": "idle"})

    # Background memory extraction — never blocks the reply.
    asyncio.create_task(_safe_extract(user_text, full_text))


async def _safe_extract(user_text: str, assistant_text: str) -> None:
    try:
        await extract_memories(user_text, assistant_text)
    except Exception:
        pass
