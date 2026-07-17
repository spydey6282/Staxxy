"""Optional embeddings via Ollama's nomic-embed-text. Degrades to None gracefully."""
from __future__ import annotations

import numpy as np

from ..ai.providers.ollama import OllamaProvider
from ..core.settings_store import get_setting

_ollama = OllamaProvider()


async def embed_text(text: str) -> bytes | None:
    """Return an embedding as float32 bytes, or None if unavailable."""
    model = get_setting("embed_model")
    if not model:
        return None
    vec = await _ollama.embed(text, model)
    if vec is None:
        return None
    return np.asarray(vec, dtype=np.float32).tobytes()


def cosine_scores(query: bytes, candidates: list[bytes | None]) -> list[float]:
    """Cosine similarity between one query vector and many candidate blobs."""
    q = np.frombuffer(query, dtype=np.float32)
    qn = np.linalg.norm(q)
    scores: list[float] = []
    for blob in candidates:
        if blob is None:
            scores.append(0.0)
            continue
        v = np.frombuffer(blob, dtype=np.float32)
        if v.shape != q.shape:
            scores.append(0.0)
            continue
        denom = qn * np.linalg.norm(v)
        scores.append(float(np.dot(q, v) / denom) if denom else 0.0)
    return scores
