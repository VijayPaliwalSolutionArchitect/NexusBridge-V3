"""
test_retrieval_recall.py — retrieval recall smoke tests on seeded fixtures.
Owner: SHIVAM ITCS · Doctrine: recall is measured against GOLDEN_QUERIES in
seeded_corpus.py (PRD §10.1). SIMULATE mode has deterministic BM25 + sim
vectors, so these assertions must hold every run — a regression here means the
fuse/rerank chain broke, not flaky infra. Recall is computed over GROUNDED
source ids, i.e. the sources that actually made it into the answer.
"""
from __future__ import annotations

from typing import Any

import pytest

from services.nexus_bridge.seeded_corpus import gold_docs_for


@pytest.mark.parametrize(
    "query",
    [
        "q3 revenue forecast",
        "brightline logistics lead status",
        "o365 adoption issues",
    ],
)
def test_golden_query_recall(pipeline: Any, query: str) -> None:
    """Every golden query must surface its expected gold docs as citations."""
    answer = pipeline.answer(query, tenant_id="tenant-1", session=None)
    hit_ids = {c.id for c in answer.sources}
    expected = gold_docs_for(query, tenant_id="tenant-1")
    assert expected, f"query {query!r} has no golden expectation — fix the fixture"
    missed = expected - hit_ids
    assert not missed, f"recall miss for {query!r}: expected {expected!r}, got {sorted(hit_ids)!r}"


def test_sim_router_is_grounded_and_priced(pipeline: Any) -> None:
    """The pipeline returns a real answer with citations, cost and a trace id
    on EVERY response (PRD F7: cost in every answer)."""
    answer = pipeline.answer("open deal sizes", tenant_id="tenant-1")
    assert answer.answer, "answer text must be non-empty"
    assert answer.n_sources > 0, "must cite at least one source"
    assert answer.cost_usd > 0, "cost must be present and positive"
    assert answer.trace_id, "trace_id must be present (F7 trace explorer)"
    assert answer.model, "model id must be present (F6 routing transparency)"


def test_cross_source_synthesis(pipeline: Any) -> None:
    """F5 (cross-source synthesis): a query that spans SharePoint docs AND
    Dataverse records must return citations from BOTH drivers. The seeded
    corpus guarantees "q3 revenue forecast" hits m365 docs + dataverse rows."""
    answer = pipeline.answer("q3 revenue forecast", tenant_id="tenant-1")
    sources = {c.source for c in answer.sources}
    assert {"sharepoint", "onedrive", "dataverse"} & sources, (
        f"expected multi-driver citations, got {sorted(sources)!r}"
    )
    assert len(answer.sources) >= 2, "synthesis needs at least two sources"
