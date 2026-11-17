"""
conftest.py — shared fixtures for the NexusBridge V2 test suite.
Owner: SHIVAM ITCS · Doctrine: tests exercise the SAME seams prod uses —
every fixture here builds real pipeline/write-service objects with SIMULATE
implementations, exactly like deps.py does under SIMULATE=1. If a test needs
a different backend (sqlite, fake router), it overrides the fixture locally;
the production composition root is never patched.

Run:   pytest tests/ -q          (from the repo root; PYTHONPATH=repo-root)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import pytest

# Repo root first so `services.*` imports resolve — same layout the api app
# relies on (services/ is a top-level package, NOT an installed wheel).
REPO_ROOT = Path(__file__).resolve().parents[1]
for p in (REPO_ROOT, REPO_ROOT / "services" / "api"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

# Force the SIMULATE world for the whole suite, BEFORE any settings singleton
# is constructed (config is module-level, read once at import time).
os.environ.setdefault("SIMULATE", "1")
os.environ.setdefault("SEED_DEMO", "1")

# ---------------------------------------------------------------------------
# FastAPI TestClient (needs httpx, which is a pinned api dependency).
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def api_client() -> Any:
    """The real FastAPI app wired through main.py — the same object uvicorn
    serves. The TestClient runs the ASGI app in-process with zero network."""
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as client:
        yield client


@pytest.fixture()
def tenant_headers() -> dict[str, str]:
    """SIMULATE auth headers (deps.get_session reads these, PRD §7 door)."""
    return {"X-Nexus-Tenant": "tenant-1", "X-Nexus-User": "u-001"}


# ---------------------------------------------------------------------------
# Pure-python pipeline (no DB, no network): the flagship hybrid retrieval
# engine wired with its deterministic sim implementations.
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def pipeline() -> Any:
    """NexusPipeline over sim connectors + sim router — deterministic seeds
    (tenant-1 / tenant-2 corpora in seeded_corpus.py)."""
    from services.ai_router.engine import default_router
    from services.common.cache import CacheClient
    from services.common.observability import recorder
    from services.connectors.dataverse_connector import make_dataverse_connector
    from services.connectors.graph_connector import make_graph_connector
    from services.common.vectorstore import VectorStore
    from services.nexus_bridge.embed import make_embedder
    from services.nexus_bridge.pipeline import NexusPipeline
    from services.nexus_bridge.rerank import make_reranker
    from services.nexus_bridge.retriever import Retriever

    retriever = Retriever(
        graph=make_graph_connector(simulate=True),
        dataverse=make_dataverse_connector(simulate=True),
        vectorstore=VectorStore.from_config(backend="sim"),
        embedder=make_embedder(backend="sim"),
    )
    return NexusPipeline(
        retriever=retriever,
        embedder=make_embedder(backend="sim"),
        router=default_router(simulate=True),
        reranker=make_reranker(backend="sim"),
        cache=CacheClient.from_settings(""),  # empty URL → dict backend (sim)
        trace=recorder,
    )


@pytest.fixture(scope="session")
def write_service() -> Any:
    """The MCP write service (guard rail + approval broker + audit sink) with
    a sim Dataverse connector — the exact shape get_write_service() returns
    under SIMULATE=1. Used by the write-confirmation choreography tests."""
    from services.mcp.approval_intent import ApprovalBroker, MemoryApprovalStore
    from services.mcp.audit_sink import MemoryAuditSink
    from services.mcp.guard_rail import GuardRail
    from services.common.session import PERSONA_CAPABILITIES, SessionContext
    from services.connectors.dataverse_connector import make_dataverse_connector
    from services.mcp.mcp_server import McpWriteService

    def session_provider(session: dict) -> SessionContext:
        persona = session.get("persona", "reader")
        caps = PERSONA_CAPABILITIES.get(persona, PERSONA_CAPABILITIES["reader"])
        return SessionContext(
            tenant_id=session.get("tenant_id", "tenant-1"),
            user_id=session.get("user_id", "u-001"),
            persona=persona,
            groups=session.get("groups", []),
            scopes=session.get("scopes", list(caps.get("scopes", []))),
            authenticated=True,
        )

    return McpWriteService(
        dataverse=make_dataverse_connector(simulate=True),
        session_provider=session_provider,
        guard=GuardRail(),
        broker=ApprovalBroker(MemoryApprovalStore()),
        audit=MemoryAuditSink(),
    )
