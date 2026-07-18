"""Provider router — picks the active provider from settings, degrades honestly."""
from __future__ import annotations

from ..core.settings_store import get_setting
from .providers.anthropic import AnthropicProvider
from .providers.base import Provider, ProviderError
from .providers.gemini import GeminiProvider
from .providers.ollama import OllamaProvider

_ollama = OllamaProvider()
_anthropic = AnthropicProvider()
_gemini = GeminiProvider()

PROVIDERS: dict[str, Provider] = {
    "ollama": _ollama,
    "anthropic": _anthropic,
    "gemini": _gemini,
}


def active_provider() -> Provider:
    name = get_setting("provider")
    return PROVIDERS.get(name, _ollama)


def active_model() -> str:
    return get_setting("chat_model")


def ollama() -> OllamaProvider:
    return _ollama


async def provider_status() -> dict:
    """Health snapshot for the Settings page and dashboard."""
    ollama_up = await _ollama.is_available()
    models = await _ollama.list_models() if ollama_up else []
    return {
        "active": get_setting("provider"),
        "chat_model": get_setting("chat_model"),
        "ollama": {"available": ollama_up, "models": models},
        "anthropic": {"available": await _anthropic.is_available()},
        "gemini": {"available": await _gemini.is_available()},
    }


__all__ = ["active_provider", "active_model", "ollama", "provider_status", "ProviderError"]
