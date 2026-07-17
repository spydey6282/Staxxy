"""Ollama provider — local models via the Ollama HTTP API."""
from __future__ import annotations

import json
import re
from typing import Any, AsyncIterator

import httpx

from ...core.config import OLLAMA_URL
from .base import ChatChunk, Provider, ProviderError, ToolCall

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)


def _strip_think(text: str) -> str:
    """Remove <think>...</think> blocks some models emit."""
    return _THINK_RE.sub("", text).strip()


class OllamaProvider(Provider):
    name = "ollama"

    def __init__(self, base_url: str = OLLAMA_URL):
        self.base_url = base_url.rstrip("/")

    async def is_available(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=3) as client:
                r = await client.get(f"{self.base_url}/api/version")
                return r.status_code == 200
        except Exception:
            return False

    async def list_models(self) -> list[str]:
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                r = await client.get(f"{self.base_url}/api/tags")
                r.raise_for_status()
                return [m["name"] for m in r.json().get("models", [])]
        except Exception:
            return []

    def _unavailable_error(self) -> ProviderError:
        return ProviderError(
            what="I couldn't reach my local brain (Ollama).",
            why=f"The Ollama server at {self.base_url} isn't responding.",
            attempted="I tried to connect to the Ollama API.",
            next_step="Make sure Ollama is running (launch the Ollama app, or run `ollama serve` in a terminal), then try again.",
        )

    async def chat_stream(
        self,
        messages: list[dict[str, Any]],
        model: str,
        tools: list[dict[str, Any]] | None = None,
    ) -> AsyncIterator[ChatChunk]:
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": True,
            "options": {"temperature": 0.7},
        }
        if tools:
            payload["tools"] = tools

        in_think = False
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(300, connect=5)) as client:
                async with client.stream(
                    "POST", f"{self.base_url}/api/chat", json=payload
                ) as resp:
                    if resp.status_code == 404:
                        await resp.aread()
                        raise ProviderError(
                            what=f"The model `{model}` isn't installed.",
                            why="Ollama returned 404 for that model name.",
                            attempted=f"I asked Ollama to run `{model}`.",
                            next_step=f"Run `ollama pull {model}` or pick an installed model in Settings.",
                        )
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line.strip():
                            continue
                        data = json.loads(line)
                        if err := data.get("error"):
                            raise ProviderError(
                                what="My local brain hit an error mid-reply.",
                                why=str(err),
                                attempted=f"Streaming a reply from `{model}`.",
                                next_step="Check the Ollama logs, or try a different model in Settings.",
                            )
                        msg = data.get("message", {})
                        chunk = ChatChunk()
                        content = msg.get("content", "")
                        # Filter <think> blocks on the fly (reasoning models).
                        if content:
                            if "<think>" in content:
                                in_think = True
                                content = content.split("<think>")[0]
                            elif "</think>" in content:
                                in_think = False
                                content = content.split("</think>")[-1]
                            elif in_think:
                                content = ""
                            chunk.text = content
                        for tc in msg.get("tool_calls", []) or []:
                            fn = tc.get("function", {})
                            args = fn.get("arguments", {})
                            if isinstance(args, str):
                                try:
                                    args = json.loads(args)
                                except json.JSONDecodeError:
                                    args = {}
                            chunk.tool_calls.append(
                                ToolCall(name=fn.get("name", ""), arguments=args)
                            )
                        chunk.done = bool(data.get("done"))
                        yield chunk
        except ProviderError:
            raise
        except (httpx.ConnectError, httpx.ConnectTimeout):
            raise self._unavailable_error()
        except httpx.HTTPError as e:
            raise ProviderError(
                what="Something went wrong talking to Ollama.",
                why=f"{type(e).__name__}: {e}",
                attempted=f"Streaming a chat reply from `{model}`.",
                next_step="Check that Ollama is running and the model is installed, then retry.",
            )

    async def complete(self, messages: list[dict[str, Any]], model: str) -> str:
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(180, connect=5)) as client:
                r = await client.post(
                    f"{self.base_url}/api/chat",
                    json={
                        "model": model,
                        "messages": messages,
                        "stream": False,
                        "options": {"temperature": 0.2},
                    },
                )
                r.raise_for_status()
                return _strip_think(r.json().get("message", {}).get("content", ""))
        except (httpx.ConnectError, httpx.ConnectTimeout):
            raise self._unavailable_error()

    async def embed(self, text: str, model: str) -> list[float] | None:
        """Get an embedding vector, or None if the embed model is unavailable."""
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                r = await client.post(
                    f"{self.base_url}/api/embed",
                    json={"model": model, "input": text},
                )
                r.raise_for_status()
                embeddings = r.json().get("embeddings") or []
                return embeddings[0] if embeddings else None
        except Exception:
            return None
