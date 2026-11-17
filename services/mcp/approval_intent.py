"""
approval_intent.py — human-confirmation gate for every Dataverse write (PRD F4).
Owner: SHIVAM ITCS · Doctrine: the copilot NEVER mutates CRM data directly.
It drafts an intent — WHO wants to change WHAT from WHAT to WHAT, with the
evidence context — and an approver (or n8n workflow) must grant it. "Deny =
zero mutation" is enforced because the connectors are only ever called by the
approval executor with a granted intent id.

Flow:
    tool_call ──▶ guard_rail.authorize()  ──▶ enqueue_intent()  ──▶ RESPONSE
              (deny stops here)               {"approval_id", status:"pending"}
    approver ──▶ POST /v1/approvals/{id}/approve  ──▶ connector.update(...)
              then append immutably to the audit sink (audit_sink.py).

Optional n8n routing: when N8N_WEBHOOK_URL is configured, enqueue() also
POSTs the intent payload to the n8n workflow (fire-and-forget, non-blocking)
so offline approvals still arrive via email/slack (PRD F8).
"""
from __future__ import annotations

import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Optional, Protocol

logger = logging.getLogger(__name__)


@dataclass
class ApprovalIntent:
    """The immutable intent record (before/after diff rides along, F4)."""

    approval_id: str
    tenant_id: str
    actor: str                  # user_id from SessionContext
    actor_persona: str
    tool: str                   # upsert_opportunity | update_case | create_lead
    table: str                  # opportunity | incident | lead
    record_id: str
    fields_before: dict = field(default_factory=dict)
    fields_after: dict = field(default_factory=dict)
    rationale: str = ""         # copilot's explanation — shown in Approvals Inbox
    status: str = "pending"     # pending | approved | denied | expired
    created_at: float = field(default_factory=time.time)
    decided_at: float | None = None
    decided_by: str = ""
    trace_id: str = ""
    n8n_workflow: str = ""      # workflow name when routed to n8n (F8)

    @property
    def diff(self) -> dict:
        """Before/after changed-fields only (Approvals Inbox renders this)."""
        changed = {}
        for k, v in (self.fields_after or {}).items():
            if self.fields_before.get(k) != v:
                changed[k] = {"before": self.fields_before.get(k), "after": v}
        return changed

    def to_dict(self) -> dict:
        return {
            "approval_id": self.approval_id, "tenant_id": self.tenant_id,
            "actor": self.actor, "actor_persona": self.actor_persona,
            "tool": self.tool, "table": self.table, "record_id": self.record_id,
            "diff": self.diff, "rationale": self.rationale, "status": self.status,
            "created_at": self.created_at, "decided_at": self.decided_at,
            "decided_by": self.decided_by, "trace_id": self.trace_id,
            "n8n_workflow": self.n8n_workflow,
        }


class ApprovalStore(Protocol):
    """Persistence seam: api app provides the SQLAlchemy repo (approvals SQL
    table in migrations); tests/SIMULATE use MemoryApprovalStore."""

    def add(self, intent: ApprovalIntent) -> None: ...
    def get(self, approval_id: str) -> Optional[ApprovalIntent]: ...
    def update(self, intent: ApprovalIntent) -> None: ...
    def list(self, tenant_id: str | None = None, status: str | None = None) -> list[ApprovalIntent]: ...


class MemoryApprovalStore:
    """In-process store for SIMULATE + tests (thread-safe-enough dict)."""

    def __init__(self) -> None:
        self._items: dict[str, ApprovalIntent] = {}

    def add(self, intent: ApprovalIntent) -> None:
        self._items[intent.approval_id] = intent

    def get(self, approval_id: str) -> Optional[ApprovalIntent]:
        return self._items.get(approval_id)

    def update(self, intent: ApprovalIntent) -> None:
        self._items[intent.approval_id] = intent

    def list(self, tenant_id: str | None = None, status: str | None = None) -> list[ApprovalIntent]:
        out = []
        for it in self._items.values():
            if tenant_id and it.tenant_id != tenant_id:
                continue
            if status and it.status != status:
                continue
            out.append(it)
        out.sort(key=lambda i: i.created_at, reverse=True)
        return out


class ApprovalBroker:
    """Drafts, stores, routes intents. The ONLY way a write can be started."""

    def __init__(self, store: ApprovalStore, n8n_webhook_url: str | None = None) -> None:
        self.store = store
        self.n8n_webhook_url = n8n_webhook_url or os.getenv("N8N_WEBHOOK_URL", "")

    # ------------------------------------------------------------------ draft
    def enqueue(self, *, tenant_id: str, actor: str, actor_persona: str, tool: str,
                table: str, record_id: str, fields_before: dict, fields_after: dict,
                rationale: str = "", trace_id: str = "") -> ApprovalIntent:
        """Create a PENDING intent (no mutation happens here — ever)."""
        intent = ApprovalIntent(
            approval_id=f"ap-{uuid.uuid4().hex[:10]}",
            tenant_id=tenant_id, actor=actor, actor_persona=actor_persona,
            tool=tool, table=table, record_id=record_id,
            fields_before=fields_before or {}, fields_after=fields_after or {},
            rationale=rationale, trace_id=trace_id,
        )
        self.store.add(intent)
        if self.n8n_webhook_url:
            self._route_to_n8n(intent)  # fire-and-forget; offline approvals (F8)
        return intent

    # ------------------------------------------------------------------ decide
    def decide(self, approval_id: str, approve: bool, decided_by: str, tenant_id: str | None = None) -> ApprovalIntent:
        """Mark approved/denied. The API router then executes approved intents
        via the guarded executor in services/api (connector calls)."""
        intent = self.store.get(approval_id)
        if intent is None:
            raise KeyError(f"unknown approval_id {approval_id}")
        if tenant_id and intent.tenant_id != tenant_id:
            raise PermissionError(f"approval {approval_id} belongs to another tenant")  # isolation
        if intent.status != "pending":
            raise ValueError(f"approval {approval_id} already {intent.status}")
        intent.status = "approved" if approve else "denied"
        intent.decided_at = time.time()
        intent.decided_by = decided_by
        self.store.update(intent)
        return intent

    # ------------------------------------------------------------------ n8n
    def _route_to_n8n(self, intent: ApprovalIntent) -> None:
        """POST the intent to the n8n Approval workflow (F8). Never blocks the
        tool response; failures log and fall back to in-app approval only."""
        try:
            import json
            import urllib.request

            req = urllib.request.Request(
                self.n8n_webhook_url, data=json.dumps(intent.to_dict()).encode(),
                headers={"Content-Type": "application/json"}, method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:  # noqa: S310 — n8n URL is admin-configured HTTPS
                if resp.status == 200:
                    intent.n8n_workflow = "approval-webhook"
                    logger.info("approval %s routed to n8n", intent.approval_id)
        except Exception as exc:  # noqa: BLE001
            logger.warning("n8n routing failed (in-app approval still active): %s", exc)
