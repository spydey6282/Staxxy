"""Gemini provider — Google's cloud brain via the REST API (free tier friendly).

A free API key from https://aistudio.google.com/apikey works: gemini-2.5-flash
has a no-cost tier. The key lives in Windows Credential Manager, same as the
Anthropic one. Uses plain httpx (no SDK) with SSE streaming.
"""
from __future__ import annotations

import json
from typing import Any, AsyncIterator

import httpx

from ...core.secrets import get_secret
from .base import ChatChunk, Provider, ProviderError, ToolCall

DEFAULT_MODEL = "gemini-2.5-flash"
_BASE = "https://generativelanguage.googleapis.com/v1beta"

# JSON-schema keys Gemini's function declarations understand; anything else
# (additionalProperties, $schema, ...) makes the API reject the request.
_SCHEMA_KEYS = {"type", "description", "properties", "required", "items", "enum", "nullable"}


def _clean_schema(schema: Any) -> Any:
    if isinstance(schema, dict):
        out: dict[str, Any] = {}
        for k, v in schema.items():
            if k not in _SCHEMA_KEYS:
                continue
            if k == "properties" and isinstance(v, dict):
                # Keys here are the USER'S property names, not schema keywords —
                # keep them all, clean only their sub-schemas.
                out[k] = {name: _clean_schema(sub) for name, sub in v.items()}
            else:
                out[k] = _clean_schema(v)
        return out
    if isinstance(schema, list):
        return [_clean_schema(v) for v in schema]
    return schema


def _validate_declaration(params: dict[str, Any]) -> dict[str, Any] | None:
    """Final guard before the API: every `required` entry must exist in
    `properties`, and an empty object schema is omitted entirely (Gemini
    rejects both). Returns None when the tool takes no parameters."""
    props = params.get("properties")
    if not isinstance(props, dict) or not props:
        return None
    required = [r for r in params.get("required", []) if r in props]
    cleaned = {k: v for k, v in params.items() if k != "required"}
    if required:
        cleaned["required"] = required
    return cleaned


def _to_gemini_tools(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ollama/OpenAI function format -> Gemini functionDeclarations."""
    decls = []
    for t in tools:
        fn = t.get("function", t)
        decl: dict[str, Any] = {
            "name": fn["name"],
            "description": fn.get("description", ""),
        }
        params = _validate_declaration(
            _clean_schema(fn.get("parameters", {"type": "object", "properties": {}}))
        )
        if params is not None:
            decl["parameters"] = params
        decls.append(decl)
    return [{"functionDeclarations": decls}]


def _to_gemini_contents(
    messages: list[dict[str, Any]],
) -> tuple[str, list[dict[str, Any]]]:
    """Split the system prompt out; convert to Gemini contents format."""
    system = ""
    contents: list[dict[str, Any]] = []

    def _append(role: str, parts: list[dict[str, Any]]) -> None:
        # Gemini prefers alternating roles — merge consecutive same-role turns.
        if contents and contents[-1]["role"] == role:
            contents[-1]["parts"].extend(parts)
        else:
            contents.append({"role": role, "parts": parts})

    for msg in messages:
        role = msg.get("role")
        if role == "system":
            system = msg.get("content", "")
        elif role == "tool":
            raw = msg.get("content", "")
            try:
                payload = json.loads(raw) if isinstance(raw, str) else raw
            except json.JSONDecodeError:
                payload = {"result": str(raw)}
            if not isinstance(payload, dict):
                payload = {"result": payload}
            name = str(msg.get("tool_call_id", "tool")).rsplit("::", 1)[0]
            _append(
                "user",
                [{"functionResponse": {"name": name, "response": payload}}],
            )
        elif role == "assistant" and msg.get("tool_calls"):
            parts: list[dict[str, Any]] = []
            if msg.get("content"):
                parts.append({"text": msg["content"]})
            for tc in msg["tool_calls"]:
                fn = tc.get("function", {})
                args = fn.get("arguments", {})
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except json.JSONDecodeError:
                        args = {}
                part: dict[str, Any] = {
                    "functionCall": {"name": fn.get("name", ""), "args": args}
                }
                # Gemini 2.5+ requires the thoughtSignature captured with the
                # call to be echoed back, or the follow-up request 400s.
                sig = (tc.get("meta") or {}).get("thought_signature")
                if sig:
                    part["thoughtSignature"] = sig
                parts.append(part)
            _append("model", parts)
        else:
            text = msg.get("content", "")
            if text:
                _append("model" if role == "assistant" else "user", [{"text": text}])
    return system, contents


class GeminiProvider(Provider):
    name = "gemini"

    def _key(self) -> str:
        key = get_secret("gemini_api_key")
        if not key:
            raise ProviderError(
                what="No Gemini API key is set.",
                why="The Gemini brain needs an API key, and none is stored yet.",
                attempted="Looking up the key in Windows Credential Manager.",
                next_step=(
                    "Grab a free key at aistudio.google.com/apikey and paste it in "
                    "Settings, or switch the provider to Ollama."
                ),
            )
        return key

    async def is_available(self) -> bool:
        return get_secret("gemini_api_key") is not None

    def _http_error(self, status: int, body: str, model: str) -> ProviderError:
        if status in (400, 401, 403) and "API_KEY" in body.upper():
            return ProviderError(
                what="My Gemini API key was rejected.",
                why="The key is invalid, expired, or mistyped.",
                attempted="Authenticating with the Gemini API.",
                next_step="Get a fresh free key at aistudio.google.com/apikey and re-save it in Settings.",
            )
        if status == 429:
            return ProviderError(
                what="I'm being rate-limited by Gemini.",
                why="The free tier allows a limited number of requests per minute/day.",
                attempted="Streaming a chat reply.",
                next_step="Wait a minute and try again, or switch to Ollama for now.",
            )
        if status == 404:
            return ProviderError(
                what=f"The Gemini model `{model}` wasn't found.",
                why="The model name is wrong or not available to this API key.",
                attempted=f"Requesting `{model}` from the Gemini API.",
                next_step="Set the model to `gemini-2.5-flash` in Settings.",
            )
        return ProviderError(
            what="The Gemini API returned an error.",
            why=f"HTTP {status}: {body[:300]}",
            attempted=f"Streaming a reply from `{model}`.",
            next_step="If this keeps happening, switch providers in Settings.",
        )

    async def chat_stream(
        self,
        messages: list[dict[str, Any]],
        model: str = DEFAULT_MODEL,
        tools: list[dict[str, Any]] | None = None,
    ) -> AsyncIterator[ChatChunk]:
        key = self._key()
        model = model or DEFAULT_MODEL
        system, contents = _to_gemini_contents(messages)
        payload: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {"temperature": 0.7},
        }
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        if tools:
            payload["tools"] = _to_gemini_tools(tools)

        calls: list[ToolCall] = []
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(300, connect=10)) as client:
                async with client.stream(
                    "POST",
                    f"{_BASE}/models/{model}:streamGenerateContent",
                    params={"alt": "sse"},
                    headers={"x-goog-api-key": key},
                    json=payload,
                ) as resp:
                    if resp.status_code != 200:
                        body = (await resp.aread()).decode("utf-8", "replace")
                        raise self._http_error(resp.status_code, body, model)
                    async for line in resp.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        try:
                            data = json.loads(line[5:].strip())
                        except json.JSONDecodeError:
                            continue
                        for cand in data.get("candidates", []):
                            for part in cand.get("content", {}).get("parts", []):
                                if text := part.get("text"):
                                    yield ChatChunk(text=text)
                                if fc := part.get("functionCall"):
                                    name = fc.get("name", "")
                                    meta = {}
                                    if sig := part.get("thoughtSignature"):
                                        meta["thought_signature"] = sig
                                    calls.append(
                                        ToolCall(
                                            name=name,
                                            arguments=dict(fc.get("args") or {}),
                                            # Gemini has no call ids; encode the name so
                                            # tool results can be matched back.
                                            id=f"{name}::{len(calls)}",
                                            meta=meta,
                                        )
                                    )
        except ProviderError:
            raise
        except httpx.HTTPError as e:
            raise ProviderError(
                what="I couldn't reach the Gemini API.",
                why=f"{type(e).__name__}: network problem between this PC and Google.",
                attempted="Opening a streaming connection.",
                next_step="Check the internet connection, then retry — or switch to Ollama.",
            )

        yield ChatChunk(done=True, tool_calls=calls)

    async def complete(
        self, messages: list[dict[str, Any]], model: str = DEFAULT_MODEL
    ) -> str:
        key = self._key()
        model = model or DEFAULT_MODEL
        system, contents = _to_gemini_contents(messages)
        payload: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {"temperature": 0.2},
        }
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(120, connect=10)) as client:
                r = await client.post(
                    f"{_BASE}/models/{model}:generateContent",
                    headers={"x-goog-api-key": key},
                    json=payload,
                )
                if r.status_code != 200:
                    raise self._http_error(r.status_code, r.text, model)
                parts = (
                    (r.json().get("candidates") or [{}])[0]
                    .get("content", {})
                    .get("parts", [])
                )
                return "".join(p.get("text", "") for p in parts).strip()
        except ProviderError:
            raise
        except httpx.HTTPError as e:
            raise ProviderError(
                what="I couldn't reach the Gemini API.",
                why=f"{type(e).__name__}: network problem between this PC and Google.",
                attempted="A completion request.",
                next_step="Check the internet connection, then retry.",
            )
