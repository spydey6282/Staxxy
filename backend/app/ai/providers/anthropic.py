"""Anthropic provider — cloud brain via the official SDK.

Inactive until Spydeyy adds an API key in Settings (stored in Windows
Credential Manager via keyring). Converts Staxxy's internal message format
(Ollama-style) to the Anthropic Messages API shape.

Note: thinking is intentionally omitted (Opus 4.8 runs without thinking when
the param is absent) — Staxxy speaks replies aloud, so latency matters more
than deep reasoning here. Enable adaptive thinking later by threading raw
content blocks through message storage so thinking blocks replay unchanged.
"""
from __future__ import annotations

import json
from typing import Any, AsyncIterator

from ...core.secrets import get_secret
from .base import ChatChunk, Provider, ProviderError, ToolCall

DEFAULT_MODEL = "claude-opus-4-8"


def _to_anthropic_tools(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ollama/OpenAI function format -> Anthropic tool format."""
    out = []
    for t in tools:
        fn = t.get("function", t)
        out.append(
            {
                "name": fn["name"],
                "description": fn.get("description", ""),
                "input_schema": fn.get("parameters", {"type": "object", "properties": {}}),
            }
        )
    return out


def _to_anthropic_messages(
    messages: list[dict[str, Any]],
) -> tuple[str, list[dict[str, Any]]]:
    """Split system prompt out; convert tool turns to Anthropic content blocks."""
    system = ""
    converted: list[dict[str, Any]] = []
    for msg in messages:
        role = msg.get("role")
        if role == "system":
            system = msg.get("content", "")
        elif role == "tool":
            block = {
                "type": "tool_result",
                "tool_use_id": msg.get("tool_call_id", ""),
                "content": str(msg.get("content", "")),
            }
            # Anthropic requires all tool results for one assistant turn in a
            # single user message — merge consecutive tool turns.
            if converted and converted[-1]["role"] == "user" and isinstance(
                converted[-1]["content"], list
            ):
                converted[-1]["content"].append(block)
            else:
                converted.append({"role": "user", "content": [block]})
        elif role == "assistant" and msg.get("tool_calls"):
            blocks: list[dict[str, Any]] = []
            if msg.get("content"):
                blocks.append({"type": "text", "text": msg["content"]})
            for i, tc in enumerate(msg["tool_calls"]):
                fn = tc.get("function", {})
                args = fn.get("arguments", {})
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except json.JSONDecodeError:
                        args = {}
                blocks.append(
                    {
                        "type": "tool_use",
                        "id": tc.get("id") or f"toolu_local_{i}",
                        "name": fn.get("name", ""),
                        "input": args,
                    }
                )
            converted.append({"role": "assistant", "content": blocks})
        else:
            converted.append({"role": role, "content": msg.get("content", "")})
    return system, converted


class AnthropicProvider(Provider):
    name = "anthropic"

    def _client(self):
        try:
            from anthropic import AsyncAnthropic
        except ImportError:
            raise ProviderError(
                what="The Anthropic SDK isn't installed.",
                why="The `anthropic` package is missing from my backend environment.",
                attempted="Importing the anthropic Python SDK.",
                next_step="Run `pip install anthropic` in backend/.venv, then restart me.",
            )
        key = get_secret("anthropic_api_key")
        if not key:
            raise ProviderError(
                what="No Anthropic API key is set.",
                why="Cloud chat needs an API key, and none is stored yet.",
                attempted="Looking up the key in Windows Credential Manager.",
                next_step="Add your Anthropic API key in Settings, or switch the provider to Ollama.",
            )
        return AsyncAnthropic(api_key=key)

    async def is_available(self) -> bool:
        return get_secret("anthropic_api_key") is not None

    async def chat_stream(
        self,
        messages: list[dict[str, Any]],
        model: str = DEFAULT_MODEL,
        tools: list[dict[str, Any]] | None = None,
    ) -> AsyncIterator[ChatChunk]:
        import anthropic

        client = self._client()
        system, converted = _to_anthropic_messages(messages)
        kwargs: dict[str, Any] = {
            "model": model or DEFAULT_MODEL,
            "max_tokens": 64000,
            "messages": converted,
        }
        if system:
            kwargs["system"] = system
        if tools:
            kwargs["tools"] = _to_anthropic_tools(tools)

        try:
            async with client.messages.stream(**kwargs) as stream:
                async for event in stream:
                    if (
                        event.type == "content_block_delta"
                        and event.delta.type == "text_delta"
                    ):
                        yield ChatChunk(text=event.delta.text)
                final = await stream.get_final_message()
        except anthropic.AuthenticationError:
            raise ProviderError(
                what="My Anthropic API key was rejected.",
                why="The key is invalid, revoked, or mistyped.",
                attempted="Authenticating with the Anthropic API.",
                next_step="Double-check the key in Settings (it should start with sk-ant-).",
            )
        except anthropic.RateLimitError:
            raise ProviderError(
                what="I'm being rate-limited by the Anthropic API.",
                why="Too many requests for the account's current tier.",
                attempted="Streaming a chat reply.",
                next_step="Wait a minute and try again, or switch to Ollama for now.",
            )
        except anthropic.APIConnectionError:
            raise ProviderError(
                what="I couldn't reach the Anthropic API.",
                why="Network problem between this PC and api.anthropic.com.",
                attempted="Opening a streaming connection.",
                next_step="Check the internet connection, then retry — or switch to Ollama.",
            )
        except anthropic.APIStatusError as e:
            raise ProviderError(
                what="The Anthropic API returned an error.",
                why=f"HTTP {e.status_code}: {e.message}",
                attempted=f"Streaming a reply from `{model}`.",
                next_step="If this persists, check status.anthropic.com or switch providers.",
            )

        chunk = ChatChunk(done=True)
        for block in final.content:
            if block.type == "tool_use":
                chunk.tool_calls.append(
                    ToolCall(name=block.name, arguments=dict(block.input), id=block.id)
                )
        yield chunk

    async def complete(
        self, messages: list[dict[str, Any]], model: str = DEFAULT_MODEL
    ) -> str:
        import anthropic

        client = self._client()
        system, converted = _to_anthropic_messages(messages)
        kwargs: dict[str, Any] = {
            "model": model or DEFAULT_MODEL,
            # Extraction/briefing outputs are deliberately short.
            "max_tokens": 4096,
            "messages": converted,
        }
        if system:
            kwargs["system"] = system
        try:
            response = await client.messages.create(**kwargs)
        except anthropic.APIConnectionError:
            raise ProviderError(
                what="I couldn't reach the Anthropic API.",
                why="Network problem between this PC and api.anthropic.com.",
                attempted="A completion request.",
                next_step="Check the internet connection, then retry.",
            )
        return next((b.text for b in response.content if b.type == "text"), "")
