"""
mcp_server.py — fastmcp MCP tool server for Dataverse writes (PRD F4/F8).
Owner: SHIVAM ITCS · Doctrine: ADOPT fastmcp (the MCP server framework); OURS
is the tool surface + the guard rail + approval choreography. MASTER-REUSE-MAP
§1: "MCP server — ADOPT fastmcp".

Write philosophy (the reason this file is small):
    The tools NEVER mutate. They 1) guard-rail the request, 2) draft an
    ApprovalIntent with a before/after diff, 3) return `pending` with the
    approval id. Execution happens only in the api approvals router, which
    re-checks the guard rail and then calls the connector — one irreversible
    path, fully audited (audit_sink.py).

Run standalone (n8n or a sidecar):   python -m services.mcp.mcp_server
The api app can also import `tool_definitions()` and register the same tools.
"""
from __future__ import annotations

import os
from typing import Any

from services.mcp.approval_intent import ApprovalBroker, MemoryApprovalStore
from services.mcp.audit_sink import AuditEntry, MemoryAuditSink, make_audit_sink
from services.mcp.guard_rail import GuardRail


class McpWriteService:
    """Holds guard rail + broker + sink; exposes the three write tools.

    The api app wires SQL-backed stores in prod; SIMULATE defaults here keep
    the whole flow demoable with zero infra (principles of SIMULATE=1).
    """

    def __init__(self, dataverse: Any, session_provider: Any, guard: GuardRail | None = None,
                 broker: ApprovalBroker | None = None, audit: Any | None = None) -> None:
        # `dataverse` = the CONNECTOR (sim or real) — execution lives there.
        self.dataverse = dataverse
        # session_provider: callable(session_dict) -> SessionContext with the
        # actor's persona/groups/scopes (set by the API from the OIDC session).
        self.session_provider = session_provider
        self.guard = guard or GuardRail()
        self.audit = audit or make_audit_sink(os.getenv("AUDIT_SINK_PATH", ""))
        self.broker = broker or ApprovalBroker(MemoryApprovalStore(), n8n_webhook_url=os.getenv("N8N_WEBHOOK_URL", ""))

    # ------------------------------------------------------------------ tools
    def upsert_opportunity(self, session: dict, opportunity_id: str, fields: dict) -> dict:
        """Update an opportunity (sales pipeline). Returns approval intent id."""
        return self._propose_write(session, tool="upsert_opportunity", table="opportunity",
                                   record_id=opportunity_id, fields=fields, rationale="Copilot upsert of opportunity")

    def update_case(self, session: dict, case_id: str, fields: dict) -> dict:
        """Update a support case (incident). Returns approval intent id."""
        return self._propose_write(session, tool="update_case", table="incident",
                                   record_id=case_id, fields=fields, rationale="Copilot update of support case")

    def create_lead(self, session: dict, fields: dict) -> dict:
        """Create a new lead. Returns approval intent id."""
        return self._propose_write(session, tool="create_lead", table="lead",
                                   record_id="__new__", fields=fields, rationale="Copilot creation of lead")

    # ------------------------------------------------------------------ worker
    def _propose_write(self, session: dict, *, tool: str, table: str, record_id: str,
                       fields: dict, rationale: str) -> dict:
        """THE choke point: guard → diff → draft intent → audit attempt.

        Returns {"status": "pending_approval", "approval_id": ...} or a
        {"status": "denied", "reason": ...} — never a mutation.
        """
        ctx = self.session_provider(session)
        decision = self.guard.authorize(ctx, tool, table)
        if not decision.allowed:
            self.audit.append(AuditEntry(
                entry_id=_eid(), approval_id="", tenant_id=ctx.tenant_id, actor=ctx.user_id,
                actor_persona=ctx.persona, action="tool_call", table=table, record_id=record_id,
                diff={}, decision="blocked", reason=decision.reason,
            ))
            return {"status": "denied", "reason": decision.reason, "tool": tool}

        # before-image for the diff (existing record) — connector read, no writes
        before = self._read_before(ctx, table, record_id)
        intent = self.broker.enqueue(
            tenant_id=ctx.tenant_id, actor=ctx.user_id, actor_persona=ctx.persona,
            tool=tool, table=table, record_id=record_id,
            fields_before=before, fields_after=fields, rationale=rationale,
        )
        # audit the ATTEMPT (decision outcome recorded when resolved)
        self.audit.append(AuditEntry(
            entry_id=_eid(), approval_id=intent.approval_id, tenant_id=ctx.tenant_id,
            actor=ctx.user_id, actor_persona=ctx.persona, action="tool_call",
            table=table, record_id=record_id, diff=intent.diff,
            decision="pending", reason=f"{tool} proposed by copilot",
        ))
        return {"status": "pending_approval", "approval_id": intent.approval_id,
                "table": table, "record_id": record_id, "diff": intent.diff,
                "message": "Human approval required before this write executes."}

    def _read_before(self, ctx: Any, table: str, record_id: str) -> dict:
        """Best-effort before-image for the diff (no writes in this path)."""
        if record_id == "__new__":
            return {}
        try:
            return dict(self.dataverse.memory.get(f"{table}::{record_id}", {})) if hasattr(self.dataverse, "memory") else {}
        except Exception:  # noqa: BLE001
            return {}


def _eid() -> str:
    import uuid
    return f"ev-{uuid.uuid4().hex[:12]}"


# ---------------------------------------------------------------------------
# fastmcp registration (imported by run-as-sidecar and by tests)
# ---------------------------------------------------------------------------

def build_fastmcp_app() -> Any:
    """Return a configured fastmcp `FastMCP` app exposing the three tools.

    fastmcp is ADOPTED ("pip install fastmcp"), the tools are OURS. Session
    context arrives via tool arg `session` (the api injects the authenticated
    SessionContext dict; standalone MCP clients pass a system-scoped one).
    """
    from fastmcp import FastMCP  # pinned optional dep — SIMULATE needs no MCP

    service = McpWriteService(
        dataverse=_sim_dataverse(),
        session_provider=_session_from_dict,
    )
    mcp = FastMCP("nexusbridge-write")

    @mcp.tool()
    def upsert_opportunity(session: dict, opportunity_id: str, fields: dict) -> dict:
        """CRM-safe upsert of an opportunity (approval-gated)."""
        return service.upsert_opportunity(session, opportunity_id, fields)

    @mcp.tool()
    def update_case(session: dict, case_id: str, fields: dict) -> dict:
        """CRM-safe update of a support case (approval-gated)."""
        return service.update_case(session, case_id, fields)

    @mcp.tool()
    def create_lead(session: dict, fields: dict) -> dict:
        """CRM-safe creation of a lead (approval-gated)."""
        return service.create_lead(session, fields)

    return mcp


def _session_from_dict(session: dict) -> Any:
    """Build a SessionContext from the caller-provided dict. Deny-by-default:
    anything missing maps to the reader persona (zero write tools).

    NOTE: write_tools/delegated token are NOT SessionContext fields — the
    context derives write_tools from the persona capabilities (session.py) and
    the refresh token rides the OIDC session store, not this object.
    """
    from services.common.session import PERSONA_CAPABILITIES, SessionContext

    persona = session.get("persona", "reader")
    caps = PERSONA_CAPABILITIES.get(persona, PERSONA_CAPABILITIES["reader"])
    return SessionContext(
        tenant_id=session.get("tenant_id", ""),
        user_id=session.get("user_id", "anonymous"),
        persona=persona,
        display_name=session.get("display_name", "Team Member"),
        groups=session.get("groups", []),
        scopes=session.get("scopes", list(caps.get("scopes", []))),
        authenticated=bool(session.get("authenticated", True)),
    )


def _sim_dataverse() -> Any:
    from services.connectors.dataverse_connector import DataverseSimConnector
    return DataverseSimConnector()


if __name__ == "__main__":  # pragma: no cover — sidecar entrypoint
    app = build_fastmcp_app()
    app.run(transport="stdio")
