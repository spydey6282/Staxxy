"""Background memory extraction — after a chat exchange, mine it for durable facts."""
from __future__ import annotations

import json
import re

from ..core.events import hub
from ..core.settings_store import get_setting
from ..memory.store import add_memory, all_memory_contents
from .personality import EXTRACTION_PROMPT
from .providers.base import ProviderError
from .router import active_model, active_provider

_JSON_RE = re.compile(r"\{.*\}", re.DOTALL)


async def extract_memories(user_text: str, assistant_text: str) -> list[dict]:
    """Run extraction over one exchange. Returns saved memories (may be empty)."""
    existing = all_memory_contents()
    existing_block = "\n".join(f"- {c}" for c in existing[-100:]) or "(none yet)"
    prompt = EXTRACTION_PROMPT.format(existing=existing_block)

    convo = f"User: {user_text}\nAssistant: {assistant_text}"
    try:
        raw = await active_provider().complete(
            [
                {"role": "system", "content": prompt},
                {"role": "user", "content": convo},
            ],
            active_model(),
        )
    except ProviderError:
        return []  # extraction is best-effort; never break chat over it

    match = _JSON_RE.search(raw)
    if not match:
        return []
    try:
        data = json.loads(match.group())
    except json.JSONDecodeError:
        return []

    saved = []
    seen_lower = {c.lower() for c in existing}
    for item in data.get("memories", [])[:5]:
        content = (item.get("content") or "").strip()
        if not content or content.lower() in seen_lower:
            continue
        mem = await add_memory(
            content,
            item.get("category", "fact"),
            item.get("importance", 3),
            source="extraction",
        )
        saved.append(mem)
        seen_lower.add(content.lower())

    if saved:
        await hub.broadcast("memories_saved", saved)
    return saved
