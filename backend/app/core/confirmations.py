"""Confirmation gate — pending approvals for risky tool calls.

The Bible's security model: never run destructive actions without explicit
permission. Chat pauses on a flagged tool, broadcasts `tool_confirm`, and
waits for Spydeyy's decision (WS `tool_decision` or REST /api/pc/confirm).
"""
from __future__ import annotations

import asyncio
from typing import Any
from uuid import uuid4

from .events import hub

_pending: dict[str, asyncio.Future[bool]] = {}

DEFAULT_TIMEOUT = 120.0


async def request_confirmation(
    name: str,
    arguments: dict[str, Any],
    summary: str,
    conversation_id: int,
    timeout: float = DEFAULT_TIMEOUT,
) -> tuple[bool, str]:
    """Ask the UI for permission. Returns (approved, reason: "user" | "timeout")."""
    confirm_id = uuid4().hex
    future: asyncio.Future[bool] = asyncio.get_running_loop().create_future()
    _pending[confirm_id] = future
    await hub.broadcast(
        "tool_confirm",
        {
            "id": confirm_id,
            "conversation_id": conversation_id,
            "name": name,
            "arguments": arguments,
            "summary": summary,
            "timeout_s": int(timeout),
        },
    )
    approved, reason = False, "timeout"
    try:
        approved = await asyncio.wait_for(future, timeout)
        reason = "user"
    except asyncio.TimeoutError:
        pass
    finally:
        _pending.pop(confirm_id, None)
        await hub.broadcast(
            "tool_confirm_resolved",
            {"id": confirm_id, "approved": approved, "reason": reason},
        )
    return approved, reason


def resolve(confirm_id: str, approved: bool) -> bool:
    """Resolve a pending confirmation. Idempotent: unknown/late ids are no-ops."""
    future = _pending.get(confirm_id)
    if future is None or future.done():
        return False
    future.set_result(approved)
    return True
