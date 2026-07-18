"""Provider interface. Every AI backend (Ollama, Anthropic, ...) implements this."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, AsyncIterator


@dataclass
class ToolCall:
    name: str
    arguments: dict[str, Any]
    id: str = ""
    # Provider-specific baggage that must round-trip with the call
    # (e.g. Gemini's thoughtSignature). Opaque to chat.py.
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class ChatChunk:
    """One streamed unit from a provider."""

    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    done: bool = False


class ProviderError(Exception):
    """Raised with an honest, user-facing explanation of what went wrong."""

    def __init__(self, what: str, why: str, attempted: str, next_step: str):
        self.what = what
        self.why = why
        self.attempted = attempted
        self.next_step = next_step
        super().__init__(what)

    def honest_message(self) -> str:
        return (
            f"{self.what}\n\n"
            f"**Why:** {self.why}\n"
            f"**What I tried:** {self.attempted}\n"
            f"**Next step:** {self.next_step}"
        )


class Provider(ABC):
    name: str = "base"

    @abstractmethod
    async def chat_stream(
        self,
        messages: list[dict[str, Any]],
        model: str,
        tools: list[dict[str, Any]] | None = None,
    ) -> AsyncIterator[ChatChunk]:
        """Stream a chat completion. Yields ChatChunk; last one has done=True."""
        ...

    @abstractmethod
    async def complete(self, messages: list[dict[str, Any]], model: str) -> str:
        """Non-streaming completion (for extraction, briefings, titles)."""
        ...

    @abstractmethod
    async def is_available(self) -> bool: ...
