"""Memory API — REST endpoints for the Memory page."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..memory.search import search_memories
from ..memory.store import add_memory, forget_memory, list_memories, update_memory

router = APIRouter(prefix="/api/memories", tags=["memory"])


class MemoryIn(BaseModel):
    content: str
    category: str = "fact"
    importance: int = 3


class MemoryUpdate(BaseModel):
    content: str | None = None
    category: str | None = None
    importance: int | None = None
    pinned: bool | None = None


@router.get("")
def get_memories(category: str | None = None) -> list[dict[str, Any]]:
    return list_memories(category)


@router.get("/search")
async def search(q: str, limit: int = 10) -> list[dict[str, Any]]:
    return await search_memories(q, limit)


@router.post("")
async def create(memory: MemoryIn) -> dict[str, Any]:
    return await add_memory(memory.content, memory.category, memory.importance, source="manual")


@router.patch("/{memory_id}")
async def patch(memory_id: int, update: MemoryUpdate) -> dict[str, Any]:
    fields = update.model_dump(exclude_none=True)
    if "pinned" in fields:
        fields["pinned"] = 1 if fields["pinned"] else 0
    result = await update_memory(memory_id, **fields)
    if result is None:
        raise HTTPException(404, "Memory not found or nothing to update")
    return result


@router.delete("/{memory_id}")
def delete(memory_id: int) -> dict[str, bool]:
    if not forget_memory(memory_id):
        raise HTTPException(404, "Memory not found")
    return {"ok": True}
