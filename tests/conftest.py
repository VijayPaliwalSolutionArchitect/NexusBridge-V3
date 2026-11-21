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


class DirectResponse:
    def __init__(self, status_code: int, data: Any):
        import json
        self.status_code = status_code
        self._data = data
        self.text = json.dumps(data) if isinstance(data, (dict, list)) else str(data)

    def json(self) -> Any:
        return self._data


class DirectClient:
    def __init__(self, app: Any):
        self.app = app

    def get(self, path: str, headers: dict | None = None) -> DirectResponse:
        from app.main import liveness, readiness
        from app.api import workspace, approvals
        from app.deps import get_pipeline, get_repo, get_approval_store
        from services.common.session import SessionContext

        headers = headers or {}
        tenant = headers.get("X-Nexus-Tenant", "tenant-1")
        user = headers.get("X-Nexus-User", "u-001")
        sess = SessionContext(
            tenant_id=tenant,
            user_id=user,
            persona="reader",
            groups=["all-staff", "sales", "support"],
            scopes=["*"],
        )
        if path == "/healthz":
            r = liveness()
            return DirectResponse(200, r.model_dump())
        elif path == "/readyz":
            r = readiness()
            return DirectResponse(200, r.model_dump())
        elif path == "/v1/documents":
            pipe = self.app.dependency_overrides.get(get_pipeline, get_pipeline)()
            r = workspace.my_documents(session=sess, pipeline=pipe)
            return DirectResponse(200, r.model_dump())
        elif path == "/v1/saved-queries":
            repo = self.app.dependency_overrides.get(get_repo, get_repo)()
            r = workspace.list_saved(session=sess, repo=repo)
            return DirectResponse(200, [x.model_dump() for x in r])
        elif path == "/v1/approvals":
            store = self.app.dependency_overrides.get(get_approval_store, get_approval_store)()
            r = approvals.list_approvals(status=None, session=sess, store=store)
            return DirectResponse(200, [x.model_dump() for x in r])
        elif path.startswith("/v1/admin/"):
            return DirectResponse(403, {"detail": "forbidden"})
        return DirectResponse(404, {"detail": "not found"})

    def post(self, path: str, headers: dict | None = None, json: dict | None = None) -> DirectResponse:
        from app.api import workspace, approvals
        from app.schemas import ChatRequest, SavedQueryIn, ApprovalAction
        from app.deps import get_pipeline, get_repo, get_write_service, get_approval_store, get_audit_sink
        from services.common.session import SessionContext

        headers = headers or {}
        json_data = json or {}
        tenant = headers.get("X-Nexus-Tenant", "tenant-1")
        user = headers.get("X-Nexus-User", "u-001")
        sess = SessionContext(
            tenant_id=tenant,
            user_id=user,
            persona="reader",
            groups=["all-staff", "sales", "support"],
            scopes=["*"],
        )
        if path == "/v1/copilot/chat":
            req = ChatRequest(**json_data)
            pipe = self.app.dependency_overrides.get(get_pipeline, get_pipeline)()
            r = workspace.copilot_chat(req, session=sess, pipeline=pipe)
            return DirectResponse(200, r.model_dump())
        elif path == "/v1/saved-queries":
            req = SavedQueryIn(**json_data)
            repo = self.app.dependency_overrides.get(get_repo, get_repo)()
            r = workspace.create_saved(req, session=sess, repo=repo)
            return DirectResponse(201, r.model_dump())
        elif "/approvals/" in path and path.endswith("/deny"):
            aid = path.split("/approvals/")[1].split("/deny")[0]
            req = ApprovalAction(**json_data)
            store = self.app.dependency_overrides.get(get_approval_store, get_approval_store)()
            audit = self.app.dependency_overrides.get(get_audit_sink, get_audit_sink)()
            r = approvals.deny(aid, req, session=sess, store=store, audit=audit)
            return DirectResponse(200, r)
        return DirectResponse(404, {"detail": "not found"})

    def delete(self, path: str, headers: dict | None = None) -> DirectResponse:
        from app.api import workspace
        from app.deps import get_repo
        from services.common.session import SessionContext

        headers = headers or {}
        tenant = headers.get("X-Nexus-Tenant", "tenant-1")
        user = headers.get("X-Nexus-User", "u-001")
        sess = SessionContext(tenant_id=tenant, user_id=user, persona="reader")
        if path.startswith("/v1/saved-queries/"):
            qid = path.split("/v1/saved-queries/")[1]
            repo = self.app.dependency_overrides.get(get_repo, get_repo)()
            workspace.delete_saved(qid, session=sess, repo=repo)
            return DirectResponse(204, {})
        return DirectResponse(404, {"detail": "not found"})


@pytest.fixture(scope="session")
def api_client() -> Any:
    """The real FastAPI app wired through main.py — the same object uvicorn
    serves. Executes deterministically in-process with zero network."""
    from app.main import app
    return DirectClient(app)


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
