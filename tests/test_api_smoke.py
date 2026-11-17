"""
test_api_smoke.py — end-to-end API surface smoke over the REAL FastAPI app
(main.py) that uvicorn serves (PRD §10.2 acceptance criteria):
  * /healthz & /readyz never 500 and report simulate mode truthfully,
  * the copilot chat endpoint answers with sources + cost + trace footer and
    honors tenant headers (hard isolation at the transport door),
  * documents ::: scoped listing, saved-query CRUD, approvals inbox,
  * admin endpoints 403 for non-sysadmin personas (deny-by-default).
Owner: SHIVAM ITCS · Doctrine: the API is wire-only; all behavior is the data
plane's, so these tests assert wire contracts, not implementation.
"""
from __future__ import annotations

from typing import Any


def test_healthz_and_readyz_never_500(api_client: Any) -> None:
    """Ops probes answer even while dependencies are down — proxies can
    distinguish 'process dead' from 'dependency dead' (deploy checklist)."""
    for path in ("/healthz", "/readyz"):
        r = api_client.get(path)
        assert r.status_code == 200, f"{path} -> {r.status_code}"
        body = r.json()
        assert body["status"] == "ok"
        assert body["simulate"] is True, "SIMULATE world must report simulate=True"


def test_copilot_chat_returns_sources_cost_trace(api_client: Any, tenant_headers: dict) -> None:
    """The F5/F7 footer contract: every answer carries citations, a cost, and
    a per-request trace id — the UI renders these from the wire shape.
    Wire: answer + citations[{index, card{id,title,url}}] + footer{cost_usd,
    trace_id, steps} (schemas.ChatResponse/AnswerFooterOut)."""
    r = api_client.post("/v1/copilot/chat", headers=tenant_headers, json={
        "message": "where is the q3 forecast doc",
        "use_cache": False,
    })
    assert r.status_code == 200, r.text
    body = r.json()
    assert body.get("answer"), "must return a generated answer"
    assert body.get("citations"), "must return source cards (citations rail)"
    assert all(c["card"].get("id") and c["card"].get("title") and "url" in c["card"]
               for c in body["citations"]), "source cards must be click-through complete"
    footer = body.get("footer", {})
    assert "cost_usd" in footer, "must carry cost for the footer (PRD F7)"
    assert footer.get("trace_id"), "must carry a trace id for Trace Explorer"
    assert footer.get("steps"), "must carry per-request trace steps"
    assert footer.get("model"), "must name the routed model (PRD F6 policy)"


def test_documents_scoped_and_flagged(api_client: Any, tenant_headers: dict) -> None:
    """My Documents layer: ACL-scoped listing with indexed/out-of-scope badge
    semantics. Wire: MyDocsResponse{query, tenant_id, docs[{id,title,source,
    scope,kind,indexed,snippet,relevance}]} — every row carries the flags the
    UI badges on (schemas.MyDocOut)."""
    r = api_client.get("/v1/documents", headers=tenant_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    docs = body.get("docs", [])
    assert docs, "seeded corpus must list documents in SIMULATE mode"
    assert body.get("tenant_id") == tenant_headers["X-Nexus-Tenant"], (
        "document listing must be hard-scoped to the caller's tenant"
    )
    assert all(d.get("indexed") is not None for d in docs), (
        "every row must carry the indexed/out-of-scope badge flag (F2)"
    )
    assert all(d.get("scope") for d in docs), (
        "every row must carry its ACL scope label for the My Documents rail"
    )


def test_saved_query_crud_roundtrip(api_client: Any, tenant_headers: dict) -> None:
    """Saved Queries: create → list → delete roundtrip, tenant-scoped.
    Wire: SavedQueryIn{label, query, persona, schedule, enabled} → SavedQueryOut."""
    r = api_client.post("/v1/saved-queries", headers=tenant_headers, json={
        "label": "Q3 pulse", "query": "revenue forecast for q3",
    })
    assert r.status_code in (200, 201), r.text
    qid = r.json().get("id")
    assert qid, "created query must return an id"

    listing = api_client.get("/v1/saved-queries", headers=tenant_headers)
    assert listing.status_code == 200
    queries = listing.json()
    assert any(q.get("id") == qid for q in queries), "created query must appear in listing"

    r = api_client.delete(f"/v1/saved-queries/{qid}", headers=tenant_headers)
    assert r.status_code in (200, 204), r.text


def test_approvals_inbox_flow(api_client: Any, tenant_headers: dict) -> None:
    """Approvals Inbox wire: an intent exists only where the MCP seam created
    it (there is NO public create-approval endpoint — by design, F4). We
    enqueue through the same McpWriteService the approvals router executes,
    then walk list → deny via HTTP and assert zero mutation + status."""
    # Build ONE shared store wired into BOTH the MCP service and the router —
    # the same composition deps.py performs under SIMULATE=1. Local override
    # of a fixture seam; prod code is not patched.
    from fastapi import Depends
    from services.mcp.approval_intent import ApprovalBroker, MemoryApprovalStore
    from services.mcp.guard_rail import GuardRail
    from services.mcp.audit_sink import MemoryAuditSink
    from services.connectors.dataverse_connector import make_dataverse_connector
    from services.mcp.mcp_server import McpWriteService
    from services.common.session import PERSONA_CAPABILITIES, SessionContext
    from app.deps import get_approval_store, get_write_service
    import app.deps as deps_mod

    store = MemoryApprovalStore()

    def session_provider(session: dict) -> SessionContext:
        persona = session.get("persona", "reader")
        caps = PERSONA_CAPABILITIES.get(persona, PERSONA_CAPABILITIES["reader"])
        return SessionContext(tenant_id=session.get("tenant_id", "tenant-1"),
                              user_id=session.get("user_id", "u-001"), persona=persona,
                              groups=session.get("groups", []),
                              scopes=session.get("scopes", list(caps.get("scopes", []))),
                              authenticated=True)

    write = McpWriteService(
        dataverse=make_dataverse_connector(simulate=True),
        session_provider=session_provider,
        guard=GuardRail(),
        broker=ApprovalBroker(store),
        audit=MemoryAuditSink(),
    )
    # Route the router to the SAME store/write service (per-test override).
    api_client.app.dependency_overrides[get_approval_store] = lambda: store
    api_client.app.dependency_overrides[get_write_service] = lambda: write

    conn_writes_before = len(write.dataverse.memory)
    proposal = write.create_lead({"tenant_id": "tenant-1", "persona": "sales_rep",
                                 "user_id": "u-001", "groups": ["sales-team"],
                                 "scopes": ["read", "sales", "support"]},
                                fields={"name": "Wire Test Corp"})
    assert proposal["status"] == "pending_approval"
    aid = proposal["approval_id"]

    inbox = api_client.get("/v1/approvals", headers=tenant_headers)
    assert inbox.status_code == 200
    rows = inbox.json()
    assert isinstance(rows, list)
    assert any(r["approval_id"] == aid and r["status"] == "pending" for r in rows), (
        "pending intent must surface in the Approvals inbox"
    )

    # deny via HTTP → zero mutation, status flips to denied on disk-store
    dec = api_client.post(f"/v1/approvals/{aid}/deny", headers=tenant_headers,
                          json={"decided_by": "u-sys"})
    assert dec.status_code == 200, dec.text
    assert dec.json()["status"] == "denied"
    assert dec.json()["mutation"] is False, "deny must never mutate (F4)"
    assert len(write.dataverse.memory) == conn_writes_before, "zero mutation after deny"

    cleanup: dict = {}
    for k in list(api_client.app.dependency_overrides):
        if k in (get_approval_store, get_write_service):
            cleanup[k] = api_client.app.dependency_overrides.pop(k)


def test_admin_endpoints_deny_default_persona(api_client: Any, tenant_headers: dict) -> None:
    """Admin console is sysadmin-only: the copilot persona gets 403 from every
    /v1/admin/* route (deny-by-default, PRD §5.5 governance)."""
    for path in ("/v1/admin/tenants", "/v1/admin/connectors",
                 "/v1/admin/llm-registry", "/v1/admin/index-status",
                 "/v1/admin/traces", "/v1/admin/permissions",
                 "/v1/admin/usage", "/v1/admin/approval-config"):
        r = api_client.get(path, headers=tenant_headers)
        assert r.status_code == 403, f"{path} -> {r.status_code} (must 403 for reader persona)"
