"""Staxxy backend — FastAPI app entry."""
from __future__ import annotations

import json
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from .ai.tools import builtin  # noqa: F401 — registers built-in tools
from .core.activity import recent_activity
from .core.db import init_db
from .core.events import hub
from .modules import chat, dashboard, memory_api, notes, settings, tasks, voice


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Staxxy", version="0.1.0", lifespan=lifespan)

app.include_router(chat.router)
app.include_router(tasks.router)
app.include_router(notes.router)
app.include_router(voice.router)
app.include_router(memory_api.router)
app.include_router(settings.router)
app.include_router(dashboard.router)


@app.get("/api/health")
async def health() -> dict:
    return {"ok": True, "name": "Staxxy", "version": "0.1.0"}


@app.get("/api/activity")
def activity(limit: int = 30) -> list[dict]:
    return recent_activity(limit)


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await hub.connect(ws)
    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if msg.get("type") == "chat":
                conversation_id = int(msg.get("conversation_id", 0))
                text = str(msg.get("text", "")).strip()
                if conversation_id and text:
                    await chat.handle_chat_message(conversation_id, text)
            elif msg.get("type") == "agent_state":
                # Frontend-driven states (listening/speaking) mirrored to all clients.
                await hub.broadcast("agent_state", {"state": msg.get("state", "idle")})
    except WebSocketDisconnect:
        pass
    finally:
        hub.disconnect(ws)
