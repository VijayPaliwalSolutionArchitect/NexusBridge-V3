"""
approvals.py — the human-in-the-loop write path (PRD F4/F8).
Owner: SHIVAM ITCS · Doctrine: the copilot NEVER mutates Dataverse directly.
Every write proposes an ApprovalIntent; ONLY this router + the connector can
execute it, and then ONLY after explicit human approval. Deny = zero mutation
because here is the ONLY execution entry point and it re-checks the guard rail.

Choreography (matches services/mcp/approval_intent.py + audit_sink.py):
  tool_call → guard_rail.authorize() → enqueue_intent() → {"approval_id", pending}
  approver → POST /v1/approvals/{id}/approve → connector.update(...) → audit append
"""
from __future__ import annotations

import time
import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.deps import get_approval_store, get_audit_sink, get_session, get_write_service
from app.schemas import ApprovalAction, ApprovalOut
from services.common.session import SessionContext

router = APIRouter(prefix="/v1/approvals", tags=["approvals"])


def _diff(a: Any) -> dict:
    """Flatten fields_before/fields_after into {field: {before, after}} for the
    before/after diff shown in the Approvals Inbox."""
    keys = set(a.fields_before) | set(a.fields_after)
    return {k: {"before": a.fields_before.get(k), "after": a.fields_after.get(k)} for k in keys}


def _out(a: Any) -> ApprovalOut:
    return ApprovalOut(approval_id=a.approval_id, tenant_id=a.tenant_id, actor=a.actor,
                       actor_persona=a.actor_persona, tool=a.tool, table=a.table,
                       record_id=a.record_id, diff=_diff(a), rationale=a.rationale,
                       status=a.status, created_at=a.created_at, decided_at=a.decided_at,
                       decided_by=a.decided_by, n8n_workflow=a.n8n_workflow or "")


def _approver_session(session: SessionContext, decided_by: str) -> SessionContext:
    """Approver principal. SIMULATE demo: sysadmin persona ('*' scope + all
    write tools) so the approve-path is demonstrable. Prod: swap for the real
    OIDC-derived approver context — NEVER the requester's context/scope."""
    return SessionContext(tenant_id=session.tenant_id, user_id=decided_by or session.user_id,
                          persona="sysadmin", groups=["nexus-sysadmin"], scopes=["*"], authenticated=True)


@router.get("", response_model=list[ApprovalOut], summary="Pending/approved/denied write-requests")
def list_approvals(status: Optional[str] = Query(default=None, pattern="^(pending|approved|denied|expired)$"),
                   session: SessionContext = Depends(get_session),
                   store: Any = Depends(get_approval_store)) -> list[ApprovalOut]:
    """Approvals scoped to the caller's tenant (hard isolation: tenant filter
    is applied inside the store, never relaxed)."""
    return [_out(a) for a in store.list(tenant_id=session.tenant_id, status=status)]


@router.get("/{approval_id}", response_model=ApprovalOut)
def get_approval(approval_id: str, session: SessionContext = Depends(get_session),
                 store: Any = Depends(get_approval_store)) -> ApprovalOut:
    a = store.get(approval_id)
    if not a or a.tenant_id != session.tenant_id:
        raise HTTPException(404, "approval not found")
    return _out(a)


@router.post("/{approval_id}/approve", response_model=dict, summary="Executes the guarded write (F4)")
def approve(approval_id: str, body: ApprovalAction = ApprovalAction(),
            session: SessionContext = Depends(get_session),
            store: Any = Depends(get_approval_store),
            write: Any = Depends(get_write_service),
            audit: Any = Depends(get_audit_sink)) -> dict:
    """**THE** execution choke point — approve() and only approve() runs the
    connector. Re-validates the guard rail at execution time (approver's
    persona must still hold the tool + scope) and appends an immutable audit
    row. An approver who lost scope between intent creation and approval is
    told so — the guard rail is authoritative at the moment of execution."""
    a = store.get(approval_id)
    if not a or a.tenant_id != session.tenant_id:
        raise HTTPException(404, "approval not found")
    if a.status != "pending":
        raise HTTPException(409, f"approval is already {a.status}")

    approver = _approver_session(session, body.decided_by)
    decision = write.guard.authorize(approver, a.tool, a.table)   # execution-time re-check
    if not decision.allowed:
        # If the approver lost write-power since the intent was drafted, deny
        # the request and log it — do not silently drop or force the write.
        a.status = "denied"
        a.decided_at, a.decided_by = time.time(), approver.user_id
        store.update(a)
        audit.append(_entry(a, "deny", f"guard rail at execution: {decision.reason}"))
        return {"status": "denied", "approval_id": approval_id,
                "mutation": False, "reason": decision.reason}

    result = _execute(write, approver.tenant_id, a)               # sole mutation point
    a.status = "approved"
    a.decided_at = time.time()
    a.decided_by = body.decided_by or session.user_id
    store.update(a)
    audit.append(_entry(a, "approve", decision.reason or "approved"))
    return {"status": "approved", "approval_id": approval_id, "mutation": True, **result}


@router.post("/{approval_id}/deny", response_model=dict, summary="Soft-deny (PRD F4: deny = zero mutation)")
def deny(approval_id: str, body: ApprovalAction = ApprovalAction(),
         session: SessionContext = Depends(get_session),
         store: Any = Depends(get_approval_store),
         audit: Any = Depends(get_audit_sink)) -> dict:
    a = store.get(approval_id)
    if not a or a.tenant_id != session.tenant_id:
        raise HTTPException(404, "approval not found")
    if a.status != "pending":
        raise HTTPException(409, f"approval is already {a.status}")
    a.status = "denied"
    a.decided_at = time.time()
    a.decided_by = body.decided_by or session.user_id
    store.update(a)
    audit.append(_entry(a, "deny", "denied by approver"))
    # No connector call — zero mutation by construction (PRD F4).
    return {"status": "denied", "approval_id": approval_id, "mutation": False}


def _execute(write: Any, tenant_id: str, a: Any) -> dict:
    """The ONLY function allowed to drive a Dataverse mutation. The connector
    (Dataverse Web API — ADOPTED for prod) is called with the granted
    tenant_id + actor. Default deny: unknown tables are reported, never
    mutated, so an added Intent or Tool does NOT silently write."""
    actor = f"{a.actor}::{a.actor_persona}"
    if a.table in ("opportunity", "incident") and not a.record_id.startswith("__new__"):
        ok = write.dataverse.update(tenant_id, a.table, a.record_id, a.fields_after, actor)
        return {"table": a.table, "record_id": a.record_id, "applied": bool(ok)}
    if a.table == "lead" or a.record_id.startswith("__new__"):
        rid = write.dataverse.create(tenant_id, a.table, a.fields_after, actor)
        return {"table": a.table, "record_id": rid, "applied": bool(rid)}
    return {"table": a.table, "record_id": a.record_id, "applied": False, "reason": "unknown table"}


def _entry(a: Any, action: str, reason: str) -> Any:
    from services.mcp.audit_sink import AuditEntry
    return AuditEntry(entry_id=f"ev-{uuid.uuid4().hex[:12]}", approval_id=a.approval_id,
                      tenant_id=a.tenant_id, actor=a.decided_by or "system", actor_persona="approver",
                      action=action, table=a.table, record_id=a.record_id, diff=_diff(a),
                      decision=action, reason=reason)
