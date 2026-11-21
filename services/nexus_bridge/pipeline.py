"""
pipeline.py — the OURS hybrid retrieval pipeline orchestrator (PRD §6.1).
Owner: SHIVAM ITCS · Doctrine: this file is THE flagship OURS core — every
step is our wiring over adopted components:
    plan → embed(bge-m3)+BM25 → parallel retrieve (Graph|Dataverse|vector)
        → RRF fuse → rerank(bge-reranker-v2-m3) → cite → generate (router)
    with Redis cache front-door and a per-request trace (PRD F7).

SIMULATE: with SIMULATE=1 every stage substitutes its deterministic mock, so
the whole pipeline demos AND passes evals with zero external services.
"""
from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Optional

from services.common.cache import CacheClient
from services.common.observability import TraceRecorder
from services.common.session import SessionContext
from services.nexus_bridge import fuse, rerank as rerank_mod
from services.nexus_bridge.cite import GroundedAnswer, SourceCard, build_source_cards, grounding_for_claims
from services.nexus_bridge.query_planner import RetrievalPlan, cache_key, plan as make_plan
from services.nexus_bridge.retriever import Retriever, SourceHit

logger = logging.getLogger(__name__)

# query→answer cache TTL (PRD §6.1b: "answer cache TTL 5m")
ANSWER_CACHE_TTL_S = 300


@dataclass
class PipelineContext:
    """Everything the pipeline bakes into one request (F7 trace inputs)."""

    trace_id: str = field(default_factory=lambda: uuid.uuid4().hex[:16])
    started_ms: float = field(default_factory=lambda: time.time() * 1000)
    steps: list[dict] = field(default_factory=list)

    def mark(self, step: str) -> None:
        self.steps.append({"step": step, "ms": round(time.time() * 1000 - self.started_ms, 1)})


class NexusPipeline:
    """Ties planner → retriever → fuse → rerank → cite → generator.

    Wire in tests exactly as prod: same constructor, same call. The only
    difference is which implementations of each seam you hand it (sim vs real)
    — that is the "switching = config, not code" doctrine at work.
    """

    def __init__(
        self,
        retriever: Retriever,
        embedder: Any,
        router: Any,               # services.ai_router.engine.Router
        reranker: Any | None = None,
        cache: CacheClient | None = None,
        trace: TraceRecorder | None = None,
        rag_prompt_builder: Any | None = None,
    ) -> None:
        self.retriever = retriever
        self.embedder = embedder
        self.router = router
        self.reranker = reranker or rerank_mod.make_reranker("sim")
        self.cache = cache
        self.trace = trace
        self.prompt_builder = rag_prompt_builder or default_rag_prompt

    # ------------------------------------------------------------------ public
    def answer(self, query: str, tenant_id: str, session: Optional[SessionContext] = None, opts: dict | None = None) -> GroundedAnswer:
        """Ask the copilot a question; returns a grounded answer + citations.

        opts: {"use_cache": bool (default True), "stream": bool} — the HTTP
        layer forwards these; streaming chunking happens at the API router, the
        pipeline always computes the full grounded answer then chunks.
        """
        if session is None:
            session = SessionContext(
                tenant_id=tenant_id,
                user_id="system",
                persona="sysadmin",
                scopes=["*"],
                groups=["all-staff", "sales", "dept-sales", "support", "dept-support", "security"],
            )
        opts = opts or {}
        ctx = PipelineContext()
        plan = make_plan(query, session)

        # ---- cache front-door (PRD §6.1b) -----------------------------------
        cached: Optional[GroundedAnswer] = None
        if opts.get("use_cache", True) and self.cache is not None:
            key = cache_key(plan, tenant_id, session.persona)
            raw = self.cache.get_answer(tenant_id, key)
            if raw:
                sources = [SourceCard(**c) for c in raw.get("citations", [])]
                cached = GroundedAnswer(
                    answer=raw.get("answer", ""),
                    sources=sources,
                    cost_usd=float(raw.get("cost_usd", 0.0)),
                    token_usage=raw.get("token_usage", {}),
                    trace_id=f"cached:{raw.get('trace_id', '')} (original {ctx.trace_id})",
                    model=raw.get("model", ""),
                    retrieval_ms=raw.get("retrieval_ms", 0),
                    warnings=raw.get("warnings", []),
                )
                cached.claims = raw.get("claims", [])
        if cached is not None:
            return cached

        ctx.mark("plan")
        # ---- retrieval ------------------------------------------------------
        legs = self.retriever.retrieve_legs(plan, tenant_id, session)
        ctx.mark("retrieve")
        # ---- RRF fuse (legs → single ranked list) -----------------------------
        fused = fuse.rrf_merge(legs, boosts=_leg_boosts(plan))
        ctx.mark("fuse")
        # ---- cross-encoder rerank (top candidates only for latency, PRD §6.1) -
        reranked = self.reranker.rank(query, fused[: min(len(fused), 12)], top_k=6)
        ctx.mark("rerank")
        # ---- build source cards + ground the answer --------------------------
        cards = build_source_cards(reranked)
        ctx.mark("cite")

        answer = self._generate(query, reranked, cards, plan, tenant_id, session)
        claims = grounding_for_claims(answer.answer, cards)
        answer.claims = claims
        answer.n_sources = len(cards)
        answer.trace_id = ctx.trace_id
        answer.retrieval_ms = int(time.time() * 1000 - ctx.started_ms)
        ctx.mark("generate")

        # ---- cache write-through (the API layer drafts the external trace
        #      via TraceRecorder.start/step/finish using ctx.steps) -----------
        answer._ctx = ctx  # expose step log to the API for the Trace footer
        if self.cache is not None and opts.get("use_cache", True):
            # TTL is fixed at construction (cache.py ttl_answer = 300s, PRD §6.1b)
            self.cache.set_answer(tenant_id, cache_key(plan, tenant_id, session.persona), answer.to_dict())
        return answer

    # ------------------------------------------------------------------ generate
    def _generate(self, query: str, hits: list[SourceHit], cards: list[SourceCard],
                  plan: RetrievalPlan, tenant_id: str, session: SessionContext) -> GroundedAnswer:
        """Route the RAG generation to the router (AI pool 'chat'), then
        attach model + cost. The router returns the raw completion; the
        prompt builder turns hits into an evidence block the model must cite.
        """
        prompt = self.prompt_builder(query, cards)
        resp = self.router.complete(pool="chat", prompt=prompt)
        return GroundedAnswer(
            answer=resp.get("text", ""),
            sources=cards,
            model=resp.get("model", "sim/sim-chat"),
            cost_usd=float(resp.get("cost_usd", 0.0)),
            token_usage=resp.get("tokens", {}),
        )


def _leg_boosts(plan: RetrievalPlan) -> dict[str, float]:
    """Map per-source planner boosts onto RRF leg names (graph leg covers both
    SharePoint + OneDrive sources, so it takes the max of their boosts)."""
    return {
        "graph": max(plan.boosts.get("sharepoint", 1.0), plan.boosts.get("onedrive", 1.0)),
        "dataverse": plan.boosts.get("dataverse", 1.0),
        "vector": 1.0,
    }


def default_rag_prompt(query: str, cards: list[SourceCard]) -> str:
    """The RAG prompt with the evidence block and citation instructions.

    Sim-generator contract: the mock LLM echoes `[src:<id>]` markers next to
    each sourced sentence so test_citation_grounding.py can assert mechanical
    grounding (PRD §10.2) — real models get the same instruction in prose.
    """
    evidence = "\n".join(
        f"[src:{c.id}] {c.title} ({c.source}) — {c.snippet[:200]}" for c in cards
    )
    return (
        "You are NexusBridge Copilot, a grounded workplace assistant. "
        "Answer the question ONLY from the evidence below. For every factual "
        "sentence, append the matching [src:<id>] marker. If the evidence "
        "cannot answer, say so and do not invent.\n\n"
        f"QUESTION: {query}\n\nEVIDENCE:\n{evidence or '(no evidence retrieved)'}\n\n"
        "ANSWER:"
    )
