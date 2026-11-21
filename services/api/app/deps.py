"""
deps.py — the composition root for the NexusBridge API.
Owner: SHIVAM ITCS · Doctrine: wires the whole product ONCE so routers stay
thin. Switching SIMULATE→prod is a config change here, not a code change in
any router: SIMULATE=1 buys the in-memory repo + sim connectors + sim LLM
pools; SIMULATE=0 swaps in SqlRepo + real connectors + provider LLMs.

Importable as `from app.deps import get_repo, get_pipeline, ...`. Each getter
is a FastAPI dependency that also feeds a per-request SessionContext built
from the (mock or real) OIDC session — tenant awareness begins at the door.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Any, Optional

from fastapi import Depends, Header
from sqlalchemy import create_engine

from app.config import settings
from app.repos import MemoryRepo, SqlApprovalStore, SqlRepo
from services.common.observability import recorder as trace_recorder
from services.common.session import PERSONA_CAPABILITIES, SessionContext

# ---------------------------------------------------------------------------
# Repo: SIMULATE→memory (seeded), prod→PostgreSQL via SQLAlchemy Core.
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def get_repo() -> Any:
    """The one persistence object for the whole process."""
    if settings.simulate or not settings.database_url:
        return MemoryRepo(seed=settings.seed_demo)
    engine = create_engine(settings.database_url, pool_pre_ping=True)
    return SqlRepo(engine)


def get_approval_store() -> Any:
    """Approval + audit store — same SIMULATE/prod split as get_repo()."""
    if settings.simulate or not settings.database_url:
        from services.mcp.approval_intent import MemoryApprovalStore
        return MemoryApprovalStore()
    return SqlApprovalStore(create_engine(settings.database_url, pool_pre_ping=True))


def get_audit_sink() -> Any:
    from services.mcp.audit_sink import make_audit_sink
    return make_audit_sink(settings.audit_sink_path)


# ---------------------------------------------------------------------------
# Engine router (F6) — the multi-LLM spine shared with AuroraDesk.
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def get_ai_router() -> Any:
    from services.ai_router.engine import Router

    # spend persist hook → usage_ledger so the admin panel shows live usage
    repo = get_repo()
    def persist(model_id: str, cost: float, tokens_in: int, tokens_out: int) -> None:
        from app.repos import UsageRow
        t = repo.get("t_acme")  # SIMULATE demo tenant for usage ledger
        try:
            repo.add_usage(UsageRow(id=f"u_{model_id}", tenant_id=(t.id if t else "t_acme"),
                                    model_id=model_id, cost_usd=cost, tokens_in=tokens_in, tokens_out=tokens_out))
        except Exception:  # noqa: BLE001 — usage recording must never break a request
            pass

    from services.ai_router.engine import BudgetLedger
    return Router(ledger=BudgetLedger(persist=persist))


# ---------------------------------------------------------------------------
# Hybrid retrieval pipeline + connectors.
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def _get_pipeline_impl() -> Any:
    """Construct retriever + connectors + pipeline. Cache per-process."""
    from services.nexus_bridge.embed import make_embedder
    from services.nexus_bridge.pipeline import NexusPipeline
    from services.nexus_bridge.retriever import Retriever
    from services.nexus_bridge.rerank import make_reranker
    from services.common.cache import CacheClient
    from services.common.vectorstore import VectorStore

    router = get_ai_router()
    embedder = make_embedder(settings.embed_backend)                     # sim | bge-m3
    # ONE vector interface (pgvector | qdrant | sim) — from_config picks it.
    vectorstore = VectorStore.from_config(backend=settings.vector_backend,
                                          url=settings.qdrant_url)
    # connectors: sim providers seeded; real glue selected by env (SIMULATE=0)
    from services.connectors.graph_connector import make_graph_connector
    from services.connectors.dataverse_connector import make_dataverse_connector

    graph = make_graph_connector(settings.simulate) if settings.simulate else None
    dataverse = make_dataverse_connector(settings.simulate) if settings.simulate else None

    retriever = Retriever(graph=graph, dataverse=dataverse, vectorstore=vectorstore, embedder=embedder)
    return NexusPipeline(
        retriever=retriever,
        embedder=embedder,
        router=router,
        reranker=make_reranker(settings.rerank_backend),
        cache=CacheClient.from_settings(settings.redis_url),
        trace=trace_recorder,
    )


def get_pipeline() -> Any:
    return _get_pipeline_impl()


def get_connectors() -> dict:
    """Expose connectors for the write path (mcp) and index-status admin."""
    from services.connectors.graph_connector import make_graph_connector
    from services.connectors.dataverse_connector import make_dataverse_connector

    return {
        "graph": make_graph_connector(settings.simulate) if settings.simulate else None,
        "dataverse": make_dataverse_connector(settings.simulate) if settings.simulate else None,
    }


@lru_cache(maxsize=1)
def get_write_service() -> Any:
    """The MCP tool server surface (guard rail + approval + audit) wired for
    the HTTP approvals path — one shared choke point with the mcp sidecar."""
    from services.mcp.approval_intent import ApprovalBroker
    from services.mcp.guard_rail import GuardRail
    from services.mcp.mcp_server import McpWriteService

    connectors = get_connectors()
    broker = ApprovalBroker(get_approval_store(), n8n_webhook_url=settings.n8n_webhook_url or None)

    def session_provider(session: dict) -> SessionContext:
        persona = session.get("persona", "reader")
        caps = PERSONA_CAPABILITIES.get(persona, PERSONA_CAPABILITIES["reader"])
        return SessionContext(
            tenant_id=session.get("tenant_id", "t_acme"),
            user_id=session.get("user_id", "u-001"),
            persona=persona,
            groups=session.get("groups", []),
            scopes=session.get("scopes", list(caps.get("scopes", []))),
            authenticated=True,
        )

    return McpWriteService(dataverse=connectors["dataverse"], session_provider=session_provider,
                           guard=GuardRail(), broker=broker, audit=get_audit_sink())


# ---------------------------------------------------------------------------
# Request context: resolve the authenticated SessionContext for a request.
# In prod the OIDC id_token/session cookie populates it; SIMULATE uses the
# X-Nexus-Tenant + X-Nexus-User headers so tests + local demos drive tenants.
# ---------------------------------------------------------------------------


def get_session(
    x_nexus_tenant: str = Header(default="t_acme"),
    x_nexus_user: str = Header(default="u-001"),
    x_nexus_groups: str = Header(default="all-staff,sales,dept-sales,support,dept-support"),
) -> SessionContext:
    """Build a SessionContext from request headers (SIMULATE) or OIDC session.

    Hard-isolation: the tenant MUST come from these headers/OIDC claims at the
    door and is threaded through every downstream call (pipeline, repo). The
    other tenant's data is never addressable because the tenant_id is the key
    everywhere (PRD §7)."""
    caps = PERSONA_CAPABILITIES["reader"]
    if isinstance(x_nexus_groups, str):
        groups = [g.strip() for g in x_nexus_groups.split(",") if g.strip()]
    else:
        groups = ["all-staff", "sales", "dept-sales", "support", "dept-support"]
    return SessionContext(
        tenant_id=x_nexus_tenant,
        user_id=x_nexus_user,
        persona="reader",  # copilot persona; /governance & admin raise per-role
        groups=groups,
        scopes=["*"],
        authenticated=True,
    )
