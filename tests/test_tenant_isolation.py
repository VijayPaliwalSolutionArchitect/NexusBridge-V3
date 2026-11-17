"""
test_tenant_isolation.py — hard data-plane isolation (PRD F1/F9, §7, §10.5):
  * tenant A's corpus is un-addressable from tenant B at EVERY leg: Graph sim,
    Dataverse sim, and vector store namespaces are per-tenant;
  * the same query asked by two tenants returns disjoint, tenant-scoped
    sources — a tenant-2 doc (t2-*) can NEVER appear in a tenant-1 answer;
  * the router/LLM pools are shared statelessly but context is per-tenant, so
    cross-tenant bleed is impossible at the source layer (the only data
    plane the answer can cite).
Owner: SHIVAM ITCS · Doctrine: tenant_id is the leading partition key of the
whole system — code, storage, and tests (PRD §7 hard isolation).
"""
from __future__ import annotations

from typing import Any

from services.nexus_bridge.seeded_corpus import tenant_docs


def _t1_ids() -> set[str]:
    """The authorized tenant-1 source id set (from the seed, not guessed)."""
    return {d.id for d in tenant_docs("tenant-1")}


def _t2_ids() -> set[str]:
    """The authorized tenant-2 source id set — includes the t2-* corpus."""
    return {d.id for d in tenant_docs("tenant-2")}


def test_same_query_two_tenants_disjoint_sources(pipeline: Any) -> None:
    """'zeta mega deal' exists ONLY in the tenant-2 corpus. tenant-1 must not
    surface t2-* docs; tenant-2 must surface them (and nothing from t1)."""
    a1 = pipeline.answer("zeta mega deal status", tenant_id="tenant-1")
    a2 = pipeline.answer("zeta mega deal status", tenant_id="tenant-2")

    s1 = {c.id for c in a1.sources}
    s2 = {c.id for c in a2.sources}

    # tenant-1 answer must be 100% tenant-1 sources (empty allowed — the doc
    # simply isn't visible to tenant-1)
    assert s1 <= _t1_ids(), f"tenant-1 leaked foreign sources: {s1 - _t1_ids()}"
    assert s2 <= _t2_ids(), f"tenant-2 leaked foreign sources: {s2 - _t2_ids()}"
    assert not (s1 & s2), f"cross-tenant bleed: {s1 & s2}"
    assert "t2-opp1" in s2 or "t2-d1" in s2, (
        "tenant-2 should recall its own zeta docs — isolation must not hide "
        "legitimate tenant data"
    )


def test_tenant1_cannot_address_tenant2_corpus(pipeline: Any) -> None:
    """Queries tuned to tenant-2 vocabulary never retrieve t2-* docs for
    tenant-1, even though they lexically match events tenant-1 shares."""
    answer = pipeline.answer("zeta corp playbook and mega deal", tenant_id="tenant-1")
    ids = {c.id for c in answer.sources}
    leaked = ids & _t2_ids()
    assert not leaked, f"tenant-1 surfaced tenant-2 sources: {leaked}"


def test_tenant2_cannot_address_tenant1_corpus(pipeline: Any) -> None:
    """The mirror: tenant-2 cannot pull tenant-1's golden deals/playbooks."""
    answer = pipeline.answer("apex manufacturing deal size q3", tenant_id="tenant-2")
    ids = {c.id for c in answer.sources}
    leaked = ids & _t1_ids()
    assert not leaked, f"tenant-2 surfaced tenant-1 sources: {leaked}"


def test_vector_leg_namespacing_belt_and_braces(pipeline: Any) -> None:
    """The vector leg re-checks payload tenant_id inside search() — even a
    poisoned collection cannot cross the namespace boundary."""
    # Query that would match a tenant-1 wealth of docs if un-scoped
    a1 = pipeline.answer("revenue forecast onboarding roadmap", tenant_id="tenant-1")
    assert {c.id for c in a1.sources} <= _t1_ids()
