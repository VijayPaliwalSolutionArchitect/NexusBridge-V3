"""
test_write_confirmation.py — the human-in-the-loop write choreography (F4/F8):
NO mutation before approval; deny = zero mutation; read-only personas can NEVER
trigger a write. This is the product's safety contract — asserted as hard
invariants against the real guard rail + broker + sim connector.
Owner: SHIVAM ITCS · Doctrine: "Deny = zero mutation" (approvals router + MCP
choke point). Contract notes so the test stays honest with the code:
  - GuardRail ROLE_TOOL_MATRIX keys personas: sales_rep / service_rep / sysadmin
    (power_user governs but is NOT a writer in the matrix).
  - DataverseSimConnector mutations live in `.memory` (dict), keyed by
    "table::record_id" — tests diff that dict before/after.
  - ApprovalBroker has NO `.get`; reads go through `.store.get(approval_id)`.
  - broker.decide(approval_id, approve, decided_by, tenant_id) returns the
    ApprovalIntent (not a dict) — status is `.status`.
  - Audit sink is append-only; blocked attempts are audited with
    decision="blocked".
"""
from __future__ import annotations

from typing import Any

import pytest


def _reader_session(tenant: str = "tenant-1") -> dict:
    """A read-only persona session — absent from ROLE_TOOL_MATRIX = zero writes."""
    return {"tenant_id": tenant, "user_id": "u-reader",
            "persona": "reader", "groups": [], "scopes": ["read"]}


def _sales_session(tenant: str = "tenant-1") -> dict:
    """A persona IN the write matrix with scopes covering the writable tables
    (sales + support) so check_scope confinement passes too (PRD §5.5)."""
    return {"tenant_id": tenant, "user_id": "u-sales",
            "persona": "sales_rep", "groups": ["sales-team"],
            "scopes": ["read", "sales", "support"]}


def test_no_mutation_before_approval(write_service: Any) -> None:
    """Proposing a write returns `pending_approval` and leaves the sim
    Dataverse store untouched until an approver executes the intent."""
    conn = write_service.dataverse
    before = dict(conn.memory)

    result = write_service.upsert_opportunity(
        _sales_session(), opportunity_id="opp-100", fields={"value": 50000, "stage": "proposal"}
    )

    assert result["status"] == "pending_approval", result
    assert result["approval_id"], "approval id must be returned for the Approvals inbox"
    # the connector accepted zero writes — mutation happens only downstream
    assert conn.memory == before, (
        "connector must have NO write before approval is executed"
    )


def test_deny_is_zero_mutation(write_service: Any) -> None:
    """A denied intent must leave the sim store byte-identical — no partial
    write, no queued write, nothing."""
    conn = write_service.dataverse
    before = dict(conn.memory)

    result = write_service.update_case(
        _sales_session(), case_id="case-9", fields={"status": "resolved", "resolution": "refund"}
    )
    assert result["status"] == "pending_approval", result

    # Admin denies via the broker (exactly what approvals.py does)
    intent = write_service.broker.store.get(result["approval_id"])
    assert intent is not None
    outcome = write_service.broker.decide(
        approval_id=result["approval_id"], approve=False,
        decided_by="u-approver", tenant_id="tenant-1",
    )
    assert outcome.status == "denied"

    after = dict(conn.memory)
    assert after == before, "denied write must be zero mutation"
    assert "incident::case-9" not in after, "case-9 must not exist after deny"


def test_approve_then_execute_mutates_once(write_service: Any) -> None:
    """Approval → execution path: an approved intent executes EXACTLY once on
    the connector, and the attempt is in the append-only audit trail (F8)."""
    conn = write_service.dataverse
    result = write_service.create_lead(_sales_session(), fields={"name": "Brightline Corp", "amount": 250000})
    assert result["status"] == "pending_approval", result

    intent = write_service.broker.store.get(result["approval_id"])
    assert intent is not None
    outcome = write_service.broker.decide(
        approval_id=result["approval_id"], approve=True,
        decided_by="u-approver", tenant_id="tenant-1",
    )
    assert outcome.status == "approved"

    # execution happens on the dataverse connector (approvals router does this)
    writes_before = len(conn.memory)
    conn.create(intent.tenant_id, intent.table, intent.fields_after, actor="u-approver")
    assert len(conn.memory) == writes_before + 1, "approved write must land exactly one record"

    # audit: the tool-call attempt was appended at proposal time (decision="pending")
    entries = write_service.audit.list(tenant_id="tenant-1")
    assert any(
        e.approval_id == result["approval_id"] and e.decision == "pending"
        for e in entries
    ), "tool-call attempt must be in the append-only audit trail"


def test_reader_persona_cannot_trigger_write(write_service: Any) -> None:
    """The guard rail is deny-by-default: a read-only persona gets `denied`
    with a reason, and NOTHING is enqueued (no approval intent, no mutation)."""
    conn = write_service.dataverse
    before = dict(conn.memory)

    result = write_service.create_lead(_reader_session(), fields={"name": "skip me"})

    assert result["status"] == "denied", result
    assert result.get("reason"), "denials must carry an explainable reason (F4)"
    assert not result.get("approval_id"), "no approval intent for denied writes"
    assert conn.memory == before, "denied write must not mutate"

    # blocked attempts are still audited — observability without mutation
    blocks = [e for e in write_service.audit.list() if e.decision == "blocked"]
    assert blocks, "blocked attempt must appear in the audit trail"
