"""Secrets stored in Windows Credential Manager via keyring — never in SQLite."""
from __future__ import annotations

import keyring

from .config import KEYRING_SERVICE


def get_secret(name: str) -> str | None:
    try:
        return keyring.get_password(KEYRING_SERVICE, name)
    except Exception:
        return None


def set_secret(name: str, value: str) -> None:
    keyring.set_password(KEYRING_SERVICE, name, value)


def delete_secret(name: str) -> None:
    try:
        keyring.delete_password(KEYRING_SERVICE, name)
    except Exception:
        pass
