"""
retriever.py — parallel multi-source retrieval (PRD §6.1 "parallel retrieval").
Owner: SHIVAM ITCS · Doctrine: connectors are participants, not the pipeline;
the retriever fans out to Graph + Dataverse + vector store CONCURRENTLY and
normalizes every hit into our SourceHit shape so downstream (fuse/rerank/cite)
never branches on provenance.

Security: every leg receives tenant_id + SessionContext and enforces ACL at
the connector boundary; the vector leg re-checks acl metadata (defense in
depth). Tenants are never mixed: each leg is instantiated per tenant.
"""
from __future__ import annotations

import concurrent.futures
import logging
from dataclasses import dataclass
from typing import Any, Protocol

from services.common.session import SessionContext
from services.nexus_bridge.query_planner import RetrievalPlan

logger = logging.getLogger(__name__)


@dataclass
class SourceHit:
    """Canonical retrieval hit consumed by fuse.py / rerank.py / cite.py.

    `evidence`: per-leg provenance list (which leg scored it and how) — used
    by the Trace footer (PRD F7) and the admin Trace Explorer.
    """

    id: str
    title: str
    source: str        # sharepoint | onedrive | dataverse | web
    url: str
    snippet: str
    excerpt: str = ""
    score: float = 0.0           # best leg score (normalized 0..1 pre-rerank)
    acl: tuple[str, ...] = ("*",)
    scope: str = ""
    extra: dict[str, Any] | None = None
    evidence: list[dict] | None = None  # [{"leg": "graph", "score": 0.9}, ...]

    def as_citation(self) -> dict:
        """The source-card payload (PRD F5) — frontend renders these shapes."""
        return {
            "id": self.id,
            "title": self.title,
            "source": self.source,
            "url": self.url,
            "snippet": self.snippet,
            "scope": self.scope,
        }


class Retriever:
    """Fans out to the three legs; every leg is tenant+session-scoped."""

    def __init__(self, graph: Any, dataverse: Any, vectorstore: Any, embedder: Any) -> None:
        self.graph = graph
        self.dataverse = dataverse
        self.vectorstore = vectorstore
        self.embedder = embedder

    # ------------------------------------------------------------------ public
    def retrieve_legs(self, plan: RetrievalPlan, tenant_id: str, session: SessionContext) -> dict[str, list[SourceHit]]:
        """Run every enabled leg concurrently; return {leg_name: hits}.

        Leg names ("graph", "dataverse", "vector") are the RRF merge keys —
        fuse.py consumes this dict directly. Parallelism mirrors the PRD's
        "parallel retrieval"; each leg failure is caught so a dead connector
        degrades gracefully and only hurts its own ranking contribution (§7).
        """
        legs: dict[str, list[SourceHit]] = {}
        futures: dict[str, concurrent.futures.Future] = {}

        source_types = plan.filters.get("source_types", [])
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            if "sharepoint" in source_types or "onedrive" in source_types:
                futures["graph"] = pool.submit(self._leg_graph, plan, tenant_id, session)
            if "dataverse" in source_types:
                futures["dataverse"] = pool.submit(self._leg_dataverse, plan, tenant_id, session)
            if self.vectorstore is not None:
                futures["vector"] = pool.submit(self._leg_vector, plan, tenant_id, session)
            for name, fut in futures.items():
                try:
                    legs[name] = fut.result()
                except Exception as exc:  # noqa: BLE001
                    logger.warning("retrieval leg '%s' failed: %s", name, exc)
                    legs[name] = []
        return legs

    # ------------------------------------------------------------------ legs
    def _leg_graph(self, plan: RetrievalPlan, tenant_id: str, session: SessionContext) -> list[SourceHit]:
        """Graph connector leg (SharePoint sites + OneDrive personal drives)."""
        scope = plan.filters.get("scope", "")
        results = self.graph.search(tenant_id, plan.canonical_query, session, top_k=plan.top_k, scope=scope)
        out: list[SourceHit] = []
        for r in results:
            out.append(SourceHit(
                id=r.id, title=r.title, source=r.source, url=r.url,
                snippet=r.snippet, excerpt=r.snippet,
                score=_norm(r.relevance), acl=tuple(r.acl), scope=r.scope,
                evidence=[{"leg": "graph", "score": float(r.relevance)}],
            ))
        return out

    def _leg_dataverse(self, plan: RetrievalPlan, tenant_id: str, session: SessionContext) -> list[SourceHit]:
        """Dataverse connector leg (opportunities/cases/leads)."""
        results = self.dataverse.search(tenant_id, plan.canonical_query, session, top_k=plan.top_k)
        out: list[SourceHit] = []
        for r in results:
            out.append(SourceHit(
                id=r.id, title=r.title, source="dataverse", url=r.url,
                snippet=r.snippet, excerpt=r.snippet,
                score=_norm(r.relevance), acl=tuple(r.acl), scope=r.scope,
                extra=r.fields, evidence=[{"leg": "dataverse", "score": float(r.relevance)}],
            ))
        return out

    def _leg_vector(self, plan: RetrievalPlan, tenant_id: str, session: SessionContext) -> list[SourceHit]:
        """Vector store leg (embedded chunks, metadata-filtered)."""
        vector = self.embedder.embed(plan.canonical_query)
        filters: dict[str, Any] = {}
        stypes = plan.filters.get("source_types", [])
        if stypes and len(stypes) < 3:
            filters["source_type"] = stypes
        if plan.filters.get("scope"):
            filters["scope"] = plan.filters["scope"]
        if not session.scopes or "*" not in session.scopes:
            filters["acl"] = list(session.groups or [])  # vector-store ACL pass
        try:
            results = self.vectorstore.search(tenant_id, vector, top_k=plan.top_k, filters=filters)
        except Exception as exc:  # noqa: BLE001
            logger.warning("vector leg failed: %s", exc)
            return []
        out: list[SourceHit] = []
        for hit in results:
            p = hit.payload or {}
            out.append(SourceHit(
                id=hit.chunk_id, title=str(p.get("title", hit.chunk_id)),
                source=str(p.get("type", "sharepoint")), url=str(p.get("url", "")),
                snippet=hit.text[:220], excerpt=hit.text,
                score=float(hit.score), acl=tuple(p.get("acl", ["*"])),
                scope=str(p.get("scope", "")), extra=p.get("extra"),
                evidence=[{"leg": "vector", "score": float(hit.score)}],
            ))
        return out

    # ------------------------------------------------------------------ merge
    @staticmethod
    def _dedupe(hits: list[SourceHit]) -> list[SourceHit]:
        """Merge same-id hits from different legs, keeping the best score and
        concatenating evidence (the trace footer shows multi-leg provenance)."""
        merged: dict[str, SourceHit] = {}
        for h in hits:
            cur = merged.get(h.id)
            if cur is None:
                merged[h.id] = h
                continue
            # keep amalgam: best score, union evidence
            h_scores = [e["score"] for e in (h.evidence or [])]
            cur_scores = [e["score"] for e in (cur.evidence or [])]
            if h_scores and cur_scores and max(h_scores) > max(cur_scores):
                cur.score = max(h_scores)
            cur.evidence = (cur.evidence or []) + (h.evidence or [])
            if not cur.excerpt and h.excerpt:
                cur.excerpt = h.excerpt
                cur.snippet = h.snippet
        # normalize best score per hit for stable fusion ordering
        for h in merged.values():
            if h.evidence:
                h.score = max(e["score"] for e in h.evidence)
        return list(merged.values())


def _norm(score: float) -> float:
    """Provider scores → roughly 0..1 (Graph rank is 0..100, ours 0..1)."""
    try:
        s = float(score)
        return s / 100.0 if s > 1.0 else s
    except (TypeError, ValueError):
        return 0.1
