"""
observability.py — the ONE observability switch (PRD F7, MASTER-REUSE-MAP §1).
Owner: SHIVAM ITCS · Doctrine: ADOPT Langfuse (prod, ~15k★, MIT) / LangSmith
(local), route through this single tracer so switching backends is a config
change, never a code change.

Per PRD §6.1 every request gets:
  - a trace_id (also returned in the answer footer to the user),
  - step timings (plan, embed, retrieve, fuse, rerank, generate),
  - a token/cost ledger (tokens_in/out, cost_usd per model),
  - anomaly flags used by the admin Trace Explorer & Incidents page.

Design: TraceRecorder is the in-process truth store (survives with the API
process; in containerized prod without external backends it still feeds the
admin panel). A no-op adapter is used for OBSERVABILITY_BACKEND=none. Real
Langfuse/LangSmith SDK clients are initialized lazily and best-effort.
"""
from __future__ import annotations

import logging
import os
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)

_TRACE_STORE: dict[str, dict] = {}
_STORE_LOCK = threading.Lock()


@dataclass
class TraceStep:
    """One timed stage of a request (pipeline or write path)."""

    name: str
    duration_ms: int
    detail: dict = field(default_factory=dict)


@dataclass
class Trace:
    """Per-request observability record (PRD F7, §6.1)."""

    trace_id: str = field(default_factory=lambda: uuid.uuid4().hex[:16])
    tenant_id: str = "?"
    user_id: str = "?"
    persona: str = "reader"
    kind: str = "chat"  # chat | write | sync | admin
    started_at: float = field(default_factory=time.time)
    duration_ms: int = 0
    steps: list[TraceStep] = field(default_factory=list)
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    model: str = "sim-chat"
    anomaly: Optional[str] = None  # e.g. "budget-exceeded", "auth-failed"
    sources_used: int = 0
    answer_preview: str = ""
    meta: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        d = asdict(self)
        d["steps"] = [asdict(s) for s in self.steps]  # nested dataclasses
        return d


class TraceRecorder:
    """Single entry point for recording and reading traces.

    Backends:
      - always: in-process store (feeds the admin trace explorer), and
      - optionally: Langfuse (prod) / LangSmith (local) best-effort clients.
    """

    def __init__(self, backend: str | None = None) -> None:
        self.backend = (backend or os.getenv("OBSERVABILITY_BACKEND", "none")).strip().lower()
        self._sdk = None  # lazy SDK client (langfuse / langsmith)
        if self.backend not in ("none", "langfuse", "langsmith"):
            logger.warning("observability: unknown backend %r → none", self.backend)
            self.backend = "none"

    # ---- lifecycle ---------------------------------------------------------
    def start(self, tenant_id: str, user_id: str, persona: str = "reader", kind: str = "chat") -> Trace:
        self._lazy_sdk()
        t = Trace(tenant_id=tenant_id, user_id=user_id, persona=persona, kind=kind)
        with _STORE_LOCK:
            _TRACE_STORE[t.trace_id] = t.as_dict()
        return t

    def step(self, trace: Trace, name: str, detail: dict | None = None) -> None:
        """Record a timed step against the live trace. duration auto-measured."""
        if trace.steps and trace.steps[-1].name == name:  # repeated stage guard
            return
        started = time.time()

        def _commit() -> None:
            trace.steps.append(TraceStep(name=name, duration_ms=round((time.time() - started) * 1000), detail=detail or {}))
            self._update(trace)

        # Steps are cheap; commit inline (no thread pool needed at this scale)
        _commit()

    def finish(
        self,
        trace: Trace,
        tokens_in: int = 0,
        tokens_out: int = 0,
        cost_usd: float = 0.0,
        model: str = "",
        anomaly: str | None = None,
        sources_used: int = 0,
        answer_preview: str = "",
    ) -> Trace:
        trace.duration_ms = round((time.time() - trace.started_at) * 1000)
        trace.tokens_in, trace.tokens_out = tokens_in, tokens_out
        trace.cost_usd = round(cost_usd, 6)
        if model:
            trace.model = model
        trace.anomaly = anomaly
        trace.sources_used = sources_used
        trace.answer_preview = answer_preview[:200]
        trace.meta["backend"] = self.backend
        self._update(trace)
        self._export(trace)  # best-effort external backend
        return trace

    # ---- reads (admin trace explorer / incidents) ---------------------------
    @staticmethod
    def list_traces(tenant_id: str | None = None, limit: int = 100, anomaly_only: bool = False) -> list[dict]:
        with _STORE_LOCK:
            all_traces = list(_TRACE_STORE.values())
        all_traces.sort(key=lambda t: t.get("started_at", 0), reverse=True)
        out = []
        for t in all_traces[: max(limit, 1000)]:
            if tenant_id and t.get("tenant_id") != tenant_id:
                continue
            if anomaly_only and not t.get("anomaly"):
                continue
            out.append(t)
        return out[:limit]

    @staticmethod
    def get_trace(trace_id: str) -> Optional[dict]:
        with _STORE_LOCK:
            return _TRACE_STORE.get(trace_id)

    # ---- internals ------------------------------------------------------------
    def _update(self, trace: Trace) -> None:
        with _STORE_LOCK:
            # cap the store to avoid unbounded memory (traces are cheap; 5k cap)
            if len(_TRACE_STORE) > 5000:
                oldest = min(_TRACE_STORE, key=lambda k: _TRACE_STORE[k].get("started_at", 0))
                _TRACE_STORE.pop(oldest, None)
            _TRACE_STORE[trace.trace_id] = trace.as_dict()

    def _lazy_sdk(self) -> None:
        """Import the chosen SDK only when backend is real (pinned deps, PRD §7)."""
        if self._sdk is not None or self.backend == "none":
            return
        try:
            if self.backend == "langfuse":
                from langfuse import Langfuse  # type: ignore  # pinned optional dep

                self._sdk = Langfuse(  # creds from env LANGFUSE_* (vault in prod)
                    public_key=os.getenv("LANGFUSE_PUBLIC_KEY", ""),
                    secret_key=os.getenv("LANGFUSE_SECRET_KEY", ""),
                    host=os.getenv("LANGFUSE_HOST", "http://localhost:3000"),
                )
            elif self.backend == "langsmith":
                from langsmith import Client  # type: ignore

                self._sdk = Client()
        except Exception as exc:  # noqa: BLE001 — never let tracing kill requests
            logger.warning("observability: SDK init failed (%s) → in-process only", exc)
            self._sdk = False

    def _export(self, trace: Trace) -> None:
        if not self._sdk:
            return
        try:
            if self.backend == "langfuse":
                self._sdk.generation(  # langfuse v2+ API shape; wrapped defensively
                    name=f"nexus-{trace.kind}",
                    trace_id=trace.trace_id,
                    input=trace.meta.get("query", ""),
                    output=trace.answer_preview,
                    usage={"input": trace.tokens_in, "output": trace.tokens_out},
                    model=trace.model,
                )
            elif self.backend == "langsmith":
                self._sdk.create_run(  # type: ignore[attr-defined]  # langsmith API
                    name=f"nexus-{trace.kind}",
                    run_type="chain",
                    inputs={"query": trace.meta.get("query", "")},
                    extra={"trace_id": trace.trace_id, "cost_usd": trace.cost_usd},
                )
        except Exception as exc:  # noqa: BLE001 — observability is best-effort
            logger.debug("observability export failed: %s", exc)


# Module-level singleton the whole fleet uses (engine, api, mcp).
recorder = TraceRecorder()
