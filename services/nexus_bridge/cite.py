"""
cite.py — citation provenance model + source cards (PRD F5, §6.1 "cite").
Owner: SHIVAM ITCS · Doctrine: every claim the copilot makes must be
attributable — an answer without citations is a hallucination risk, and the
evals gate (PRD §10.2) enforces claim→source-card grounding mechanically.

Two responsibilities:
  1. SourceCard — the immutable citation record (rendered by the frontend
     Sources rail; click-through to the real doc URL).
  2. GroundedAnswer — the final pipeline product: text + ordered source cards
     + per-claim grounding evidence, plus cost/trace footer data (F7).

Grounded-citation check (used by tests/test_citation_grounding.py):
    every non-trivial claim in the answer text must map to ≥1 source card
    whose title/excerpt contains the claim's key terms. The sim generator
    embeds `[src:dN]` markers so grounding is assertable deterministically.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class SourceCard:
    """One citation, as delivered to the UI Sources rail (PRD §4.1/§6.1)."""

    id: str
    title: str
    source: str          # sharepoint | onedrive | dataverse
    url: str
    snippet: str
    scope: str = ""
    rank: int = 0        # 1-based display order after rerank

    def to_dict(self) -> dict:
        return {
            "id": self.id, "title": self.title, "source": self.source,
            "url": self.url, "snippet": self.snippet[:300],
            "scope": self.scope, "rank": self.rank,
        }


@dataclass
class GroundedAnswer:
    """Pipeline output: answer + citations + per-claim grounding + cost/trace.

    `cost` and `trace_id` ride EVERY answer — the frontend footer renders
    them (PRD F7: cost in every answer; trace link for admins).
    """

    answer: str
    sources: list[SourceCard]
    claims: list[dict] = field(default_factory=list)    # [{"claim", "source_ids"}]
    cost_usd: float = 0.0
    token_usage: dict = field(default_factory=dict)
    trace_id: str = ""
    model: str = ""
    retrieval_ms: int = 0
    n_sources: int = 0
    warnings: list[str] = field(default_factory=list)
    # runtime-only annotation-carrier for the pipeline's step log (the API
    # reads it to build the trace footer F7); excluded from to_dict().
    _ctx: Any = field(default=None, repr=False, compare=False)

    def to_dict(self) -> dict:
        return {
            "answer": self.answer,
            "citations": [c.to_dict() for c in sorted(self.sources, key=lambda c: c.rank)],
            "n_sources": len(self.sources),
            "cost_usd": round(self.cost_usd, 6),
            "token_usage": self.token_usage,
            "trace_id": self.trace_id,
            "model": self.model,
            "retrieval_ms": self.retrieval_ms,
            "warnings": self.warnings,
        }


def build_source_cards(hits: list, rank_offset: int = 1) -> list[SourceCard]:
    """Promote retrieval hits (SourceHit) to immutable cards with rank order."""
    cards: list[SourceCard] = []
    for i, h in enumerate(hits, start=rank_offset):
        cards.append(SourceCard(
            id=h.id, title=h.title, source=h.source, url=h.url,
            snippet=(h.excerpt or h.snippet)[:400], scope=h.scope, rank=i,
        ))
    return cards


_CLAIM_SPLIT = re.compile(r"(?<=[.!?])\s+")


def split_claims(answer: str) -> list[str]:
    """Sentence-level claim segmentation for grounding checks (PRD §10.2)."""
    return [s.strip() for s in _CLAIM_SPLIT.split(answer) if len(s.strip()) > 8]


def grounding_for_claims(answer: str, cards: list[SourceCard]) -> list[dict]:
    """Map sentences → supporting cards by key-term overlap.

    A sentence is "grounded" if ≥1 card title+snippet contains at least one
    of its substantive keywords. The sim generator's `[src:...]` markers make
    this exact in tests; real answers rely on overlap heuristics.
    """
    claims: list[dict] = []
    for sentence in split_claims(answer):
        src_marks = re.findall(r"\[src:([\w\-\.]+)\]", sentence)
        if src_marks:
            # deterministic markers → exact mapping
            claims.append({"claim": sentence, "grounded": True, "source_ids": src_marks})
            continue
        key_terms = [w for w in re.findall(r"[A-Za-z][A-Za-z0-9\-]{2,}", sentence.lower()) if w not in _STOPWORDS]
        matched: list[str] = []
        for card in cards:
            haystack = f"{card.title} {card.snippet}".lower()
            if sum(1 for t in set(key_terms) if t in haystack) >= 1:
                matched.append(card.id)
        claims.append({"claim": sentence, "grounded": bool(matched), "source_ids": matched[:4]})
    return claims


_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "have", "from", "was", "are",
    "you", "your", "our", "their", "what", "where", "when", "which", "were",
    "been", "will", "would", "can", "could", "should", "has", "had", "its",
    "all", "any", "but", "not", "one", "how", "about", "into", "than", "them",
}
