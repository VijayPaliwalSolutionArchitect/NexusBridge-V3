"""
rerank.py — cross-encoder reranking: ADOPT bge-reranker-v2-m3 (BAAI, MIT).
Owner: SHIVAM ITCS · Doctrine: retrieval = cheap recall (BM25 + bi-encoder
bge-m3), then precision via cross-encoder rerank (PRD §6.1 "rerank
bge-reranker-v2-m3"). We own the orchestration, they own the weights.

SIMULATE: deterministic shallow reranker — lexical overlap + position bias —
so recall/grounding evals run without model weights. The interface (rank()
taking (query, candidates)) is the same either way.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Protocol

from services.nexus_bridge.retriever import SourceHit

logger = logging.getLogger(__name__)


class Reranker(Protocol):
    def rank(self, query: str, candidates: list[SourceHit], top_k: int = 8) -> list[SourceHit]: ...


@dataclass
class BgeRerankerV2M3:
    """Real cross-encoder via sentence-transformers CrossEncoder (lazy load)."""

    model_name: str = "BAAI/bge-reranker-v2-m3"
    _model: object = field(default=None, repr=False)

    def _load(self) -> None:
        if self._model is None:
            from sentence_transformers import CrossEncoder  # pinned optional dep

            self._model = CrossEncoder(self.model_name)

    def rank(self, query: str, candidates: list[SourceHit], top_k: int = 8) -> list[SourceHit]:
        self._load()
        pairs = [[query, (c.excerpt or c.snippet)[:2000]] for c in candidates]
        scores = self._model.predict(pairs)  # type: ignore[union-attr]
        ranked = sorted(zip(candidates, scores), key=lambda x: float(x[1]), reverse=True)
        out = [c for c, s in ranked[:top_k]]
        for c, s in ranked[:top_k]:
            c.evidence = (c.evidence or []) + [{"leg": "rerank", "score": round(float(s), 4)}]
        return out


@dataclass
class SimReranker:
    """Deterministic stand-in: token overlap score + position tiebreak.

    The score model — cosine-ish overlap of query terms in the excerpt —
    correlates well enough with the cross-encoder for the seeded corpus and
    stays 100% deterministic, so evals gate (PRD §10) is CI-green offline.
    """

    def rank(self, query: str, candidates: list[SourceHit], top_k: int = 8) -> list[SourceHit]:
        q_terms = set(query.lower().split())
        scored: list[tuple[float, int, SourceHit]] = []
        for idx, c in enumerate(candidates):
            text = (c.excerpt or c.snippet or c.title).lower()
            overlap = sum(1 for t in q_terms if t in text)
            # position-bias term /1000 keeps stable ordering on full ties
            score = overlap + 1e-6 * (len(candidates) - idx)
            scored.append((score, idx, c))
        scored.sort(key=lambda x: (-x[0], x[1]))
        out = [c for _, _, c in scored[:top_k]]
        for s, _, c in scored[:top_k]:
            c.evidence = (c.evidence or []) + [{"leg": "rerank", "score": round(s, 4)}]
        return out


def make_reranker(backend: str = "sim") -> Reranker:
    """'sim' (deterministic) | 'bge-reranker-v2-m3' (real weights)."""
    return BgeRerankerV2M3() if backend == "bge-reranker-v2-m3" else SimReranker()
