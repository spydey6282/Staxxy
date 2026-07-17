"""Hybrid memory search: FTS5 keyword + cosine over embeddings (if available)."""
from __future__ import annotations

import re
from typing import Any

from ..core.db import get_db, rows_to_dicts
from .embeddings import cosine_scores, embed_text


def _fts_query(text: str) -> str:
    """Build a safe OR query of sanitized terms for FTS5."""
    terms = re.findall(r"[A-Za-z0-9]{2,}", text)
    return " OR ".join(f'"{t}"' for t in terms[:12])


def _keyword_search(query: str, limit: int) -> list[dict[str, Any]]:
    fts = _fts_query(query)
    if not fts:
        return []
    with get_db() as db:
        rows = db.execute(
            "SELECT m.id, m.category, m.content, m.importance, m.pinned, "
            "bm25(memories_fts) AS rank "
            "FROM memories_fts JOIN memories m ON m.id = memories_fts.rowid "
            "WHERE memories_fts MATCH ? ORDER BY rank LIMIT ?",
            (fts, limit),
        ).fetchall()
    return rows_to_dicts(rows)


async def search_memories(query: str, limit: int = 8) -> list[dict[str, Any]]:
    """Merge keyword and semantic scores; always include pinned memories."""
    scored: dict[int, dict[str, Any]] = {}

    # 1. Keyword (FTS5, bm25: lower = better)
    for i, row in enumerate(_keyword_search(query, limit * 2)):
        row["score"] = 1.0 - (i / (limit * 2))  # rank-based score
        scored[row["id"]] = row

    # 2. Semantic (cosine over embeddings) — optional
    qvec = await embed_text(query)
    if qvec is not None:
        with get_db() as db:
            rows = db.execute(
                "SELECT id, category, content, importance, pinned, embedding FROM memories "
                "WHERE embedding IS NOT NULL"
            ).fetchall()
        if rows:
            sims = cosine_scores(qvec, [r["embedding"] for r in rows])
            for r, sim in zip(rows, sims):
                if sim < 0.35:
                    continue
                existing = scored.get(r["id"])
                if existing:
                    existing["score"] = max(existing["score"], sim) + 0.15  # both signals
                else:
                    scored[r["id"]] = {
                        "id": r["id"],
                        "category": r["category"],
                        "content": r["content"],
                        "importance": r["importance"],
                        "pinned": r["pinned"],
                        "score": sim,
                    }

    # 3. Pinned memories always surface
    with get_db() as db:
        pinned = db.execute(
            "SELECT id, category, content, importance, pinned FROM memories WHERE pinned = 1"
        ).fetchall()
    for r in pinned:
        if r["id"] not in scored:
            scored[r["id"]] = {**dict(r), "score": 0.99}

    ranked = sorted(
        scored.values(),
        key=lambda m: (m["score"], m["importance"]),
        reverse=True,
    )
    return ranked[:limit]


async def memories_block_for_prompt(query: str, limit: int = 8) -> str:
    """Format top memories as a bullet list for the system prompt."""
    results = await search_memories(query, limit)
    if not results:
        return ""
    return "\n".join(f"- [{m['category']}] {m['content']}" for m in results)
