"""
query_planner.py — turn a natural language question into a retrieval plan.
Owner: SHIVAM ITCS · Doctrine: the planner is the first layer of the hybrid
retrieval pipeline (PRD §6.1) and the seam where AuroraDesk inserts its own
query rewriting later — the interface stays shared.

Responsibilities:
  1. Canonicalize the question (strip filler, normalize whitespace/case).
  2. Detect intent hints: entity names (opportunity/case/lead), source types
     (sharepoint/onedrive/dataverse), time frames, languages (PRD F2).
  3. Emit a Plan: embed+bm25 flags, metadata filters (type, scope, dates),
     per-source boosts, top-k budgets, and an optional cached canonical form
     for the query→answer cache key (PRD §6.1b).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

# Source-type lexicon: which words imply which connector (PRD F2).
_SOURCE_HINTS: dict[str, list[str]] = {
    "sharepoint": ["sharepoint", "site", "document", "doc", "folder", "presentation", "deck", "pptx", "xlsx", "meeting", "policy", "roadmap", "forecast", "report"],
    "onedrive": ["onedrive", "my drive", "personal", "runbook", "pdf"],
    "dataverse": ["opportunity", "case", "lead", "deal", "record", "ticket", "incident", "crm", "dynamics", "stage", "pipeline"],
}
_SEARCH_VERBS = re.compile(r"^(where|what|which|how|who|when|show|list|find|give|tell|summarize|is|are|does)\b", re.I)


@dataclass
class RetrievalPlan:
    """Output of the planner — everything the retriever needs.

    Attributes:
        canonical_query: normalized query (cache key input, PRD §6.1b).
        use_embedding:   run the semantic (dense) leg?
        use_bm25:        run the lexical (BM25) leg?
        filters:         metadata filters pushed down to connectors/vector store
        boosts:          per-source ranking multipliers (dataverse 1.15 default
                         so live records nudge ahead of static docs for
                         entity questions)
        top_k:           per-leg candidate pool before fusion
        language:        detected language (PRD F2 multilingual)
    """

    canonical_query: str
    filters: dict = field(default_factory=dict)
    boosts: dict = field(default_factory=lambda: {"sharepoint": 1.0, "onedrive": 1.0, "dataverse": 1.0})
    use_embedding: bool = True
    use_bm25: bool = True
    top_k: int = 15
    language: str = "en"
    hints: list[str] = field(default_factory=list)


def canonicalize(query: str) -> str:
    """Lowercase, strip punctuation, squeeze whitespace, drop filler words."""
    q = re.sub(r"[^a-z0-9\s]", " ", query.lower())
    q = re.sub(r"\s+", " ", q).strip()
    q = re.sub(r"\b(please|could you|can you|hey|hi|the|a|an)\b", " ", q)
    return re.sub(r"\s+", " ", q).strip()


def _detect_language(query: str) -> str:
    """Cheap script-range detector — Hindi/Devanagari etc. → route to
    bge-multilingual index (PRD §9: language detection for index routing)."""
    if re.search(r"[\u0900-\u097F]", query):  # Devanagari
        return "hi"
    if re.search(r"[\u0600-\u06FF]", query):  # Arabic
        return "ar"
    return "en"


def plan(query: str, session: object | None = None) -> RetrievalPlan:
    """Build the RetrievalPlan for a user question.

    session: SessionContext (unused today except future personalization —
    kept in the signature so the UI and connectors don't change when we add
    persona-aware planning).
    """
    canonical = canonicalize(query) or " "
    filters: dict = {}
    hints: list[str] = []
    for source, words in _SOURCE_HINTS.items():
        if any(w in canonical for w in words):
            hints.append(source)
    if hints:
        # One source hinted → restrict that connector (precision win);
        # no hint → hybrid across everything (recall win).
        filters["source_types"] = hints
    else:
        filters["source_types"] = ["sharepoint", "onedrive", "dataverse"]

    boosts = {"sharepoint": 1.0, "onedrive": 1.0, "dataverse": 1.0}
    if any(w in canonical for w in _SOURCE_HINTS["dataverse"]):
        boosts["dataverse"] = 1.15  # entity questions → records slightly ahead

    return RetrievalPlan(
        canonical_query=canonical,
        filters=filters,
        boosts=boosts,
        use_embedding=True,
        use_bm25=True,
        top_k=15,
        language=_detect_language(query),
        hints=hints,
    )


def cache_key(plan: RetrievalPlan, tenant_id: str, persona: str) -> str:
    """Canonical cache key: tenant + persona + canonical query.

    Persona in the key because a sysadmin's grounded answer can legitimately
    differ from a reader's (ACL-filtered corpus) — PRD §6.1b wording.
    """
    return f"{tenant_id}|{persona}|{plan.canonical_query}"
