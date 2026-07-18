"""Staxxy backend — FastAPI app entry."""
from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .ai.tools import builtin  # noqa: F401 — registers built-in tools
from .core import confirmations
from .core.activity import recent_activity
from .core.db import init_db
from .core.events import hub
from .modules import chat, dashboard, memory_api, notes, pc, settings, tasks, voice
from .voice.ears import ears


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    ears.start(asyncio.get_running_loop())
    yield
    ears.stop()


app = FastAPI(title="Staxxy", version="0.1.0", lifespan=lifespan)

# The Tauri webview serves the UI from its own origin (tauri.localhost) and
# calls this API cross-origin; the Vite dev server proxies instead.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://tauri.localhost",
        "https://tauri.localhost",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(tasks.router)
app.include_router(notes.router)
app.include_router(voice.router)
app.include_router(memory_api.router)
app.include_router(settings.router)
app.include_router(dashboard.router)
app.include_router(pc.router)


@app.get("/api/health")
async def health() -> dict:
    return {"ok": True, "name": "Staxxy", "version": "0.1.0"}


@app.get("/api/activity")
def activity(limit: int = 30, kind: str | None = None) -> list[dict]:
    return recent_activity(limit, kind)


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await hub.connect(ws)
    # Chat turns run as tasks so this loop keeps reading frames (tool
    # confirmations arrive mid-turn). Keep refs so tasks aren't GC'd.
    turns: set[asyncio.Task] = set()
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
                    task = asyncio.create_task(chat.run_chat_turn(conversation_id, text))
                    turns.add(task)
                    task.add_done_callback(turns.discard)
            elif msg.get("type") == "tool_decision":
                confirmations.resolve(str(msg.get("id", "")), bool(msg.get("approved")))
            elif msg.get("type") == "agent_state":
                # Frontend-driven states (listening/speaking) mirrored to all clients.
                await hub.broadcast("agent_state", {"state": msg.get("state", "idle")})
    except WebSocketDisconnect:
        pass
    finally:
        hub.disconnect(ws)
        # Let in-flight turns finish; their broadcasts still reach other clients.
