"""Tool registry — the seed of Staxxy's plugin architecture.

Each tool = JSON schema (sent to the model) + async executor. Adding a
capability later (Spotify, PC control, ...) means registering more tools here.
"""
from __future__ import annotations

import inspect
import json
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

Executor = Callable[..., Awaitable[str]]


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    executor: Executor
    confirm: str = "no"  # "no" | "risky" | "always" — gate before execution

    def to_schema(self) -> dict[str, Any]:
        """Ollama/OpenAI function-calling schema."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(
        self, name: str, description: str, parameters: dict[str, Any], confirm: str = "no"
    ) -> Callable[[Executor], Executor]:
        def decorator(fn: Executor) -> Executor:
            self._tools[name] = Tool(name, description, parameters, fn, confirm)
            return fn

        return decorator

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def schemas(self) -> list[dict[str, Any]]:
        return [t.to_schema() for t in self._tools.values()]

    async def execute(self, name: str, arguments: dict[str, Any]) -> str:
        tool = self._tools.get(name)
        if tool is None:
            return json.dumps({"error": f"Unknown tool: {name}"})
        try:
            sig = inspect.signature(tool.executor)
            kwargs = {k: v for k, v in arguments.items() if k in sig.parameters}
            result = await tool.executor(**kwargs)
            return result
        except Exception as e:  # honest failure back to the model
            return json.dumps({"error": f"{type(e).__name__}: {e}"})


registry = ToolRegistry()
