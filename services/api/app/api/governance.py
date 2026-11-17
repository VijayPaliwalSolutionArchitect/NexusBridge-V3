"""
governance.py — department power-user settings for a tenant (PRD F-administration).
Owner: SHIVAM ITCS · Doctrine: governance is per-TENANT policy that shapes the
guard rail. It sets: the data scopes the department is allowed to search, the
write-tool toggles per role (which feed guard_rail's role→tool matrix), the
approval thresholds (above which a write must go to n8n, below which any
approver is fine), and the audit-export flag. No secrets — policy only.
"""
from __future__ import annotations

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.deps import get_approval_store, get_repo, get_session
from app.schemas import GovernanceIn, GovernanceOut
from services.common.session import SessionContext

router = APIRouter(prefix="/v1/governance", tags=["governance"])


@router.get("", response_model=GovernanceOut)
def get_governance(session: SessionContext = Depends(get_session),
                   repo: Any = Depends(get_repo)) -> GovernanceOut:
    # get_governance already returns a strict deny-by-default baseline when a
    # tenant has no config — a power user must explicitly widen it (PRD §7).
    g = repo.get_governance(session.tenant_id)
    return GovernanceOut(**asdict(g))


@router.put("", response_model=GovernanceOut)
def put_governance(body: GovernanceIn, session: SessionContext = Depends(get_session),
                   repo: Any = Depends(get_repo)) -> GovernanceOut:
    # Only a sysadmin/power-user may change policy. In SIMULATE the caller's
    # persona comes from the header; in prod it is OIDC-asserted server-side.
    if session.persona not in ("sysadmin", "power-user"):
        raise HTTPException(403, "insufficient persona to change governance")
    g = repo.get_governance(session.tenant_id)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(g, k, v)
    repo.update_governance(g)
    return GovernanceOut(**asdict(g))


@router.post("/audit/export", response_model=dict)
def export_audit(session: SessionContext = Depends(get_session),
                 repo: Any = Depends(get_repo),
                 approvals: Any = Depends(get_approval_store)) -> dict:
    """Request an auditable export of this tenant's policy + approvals. Real
    impl writes a tenant-partitioned report to durable storage and returns
    a signed URL; SIMULATE returns the policy + approval count inline so the UI
    renders it without external storage."""
    g = repo.get_governance(session.tenant_id)
    pending = approvals.list(session.tenant_id, "pending")
    return {"tenant_id": session.tenant_id, "policy": asdict(g),
            "pending_approvals": len(pending), "exported_at": ""}
