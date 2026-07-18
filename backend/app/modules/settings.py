"""Settings module — settings CRUD + provider status + secrets."""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from ..ai.router import provider_status
from ..core.secrets import delete_secret, get_secret, set_secret
from ..core.settings_store import get_all_settings, set_setting

router = APIRouter(prefix="/api/settings", tags=["settings"])

ALLOWED_KEYS = {
    "user_name",
    "provider",
    "chat_model",
    "embed_model",
    "tts_voice",
    "tts_rate",
    "auto_speak",
    "break_reminders",
    "break_interval_min",
    "pc_confirm_risky",
    "wake_word",
    "input_device",
    "output_device",
    "model_ollama",
    "model_gemini",
    "model_anthropic",
}


# Secrets that may live in Windows Credential Manager (never in SQLite).
ALLOWED_SECRETS = {"anthropic_api_key", "gemini_api_key"}


class SettingsPatch(BaseModel):
    values: dict[str, str]


class SecretIn(BaseModel):
    name: str
    value: str


@router.get("")
def get_settings() -> dict[str, str]:
    return get_all_settings()


@router.patch("")
def patch_settings(patch: SettingsPatch) -> dict[str, str]:
    for key, value in patch.values.items():
        if key in ALLOWED_KEYS:
            set_setting(key, value)
    return get_all_settings()


@router.get("/providers")
async def providers() -> dict:
    return await provider_status()


@router.post("/secrets")
def save_secret(secret: SecretIn) -> dict:
    if secret.name not in ALLOWED_SECRETS:
        return {"ok": False, "error": "Unknown secret name"}
    set_secret(secret.name, secret.value)
    return {"ok": True}


@router.get("/secrets/{name}")
def secret_status(name: str) -> dict:
    return {"name": name, "set": get_secret(name) is not None}


@router.delete("/secrets/{name}")
def remove_secret(name: str) -> dict:
    delete_secret(name)
    return {"ok": True}
