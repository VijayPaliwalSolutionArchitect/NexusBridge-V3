"""
test_citation_grounding.py — every claim in an answer must be backed by a
source card (PRD F3: "citations on every claim"; the no-hallucination gate).
Owner: SHIVAM ITCS · Doctrine: grounding is an inviolable product property,
not a nice-to-have. The sim generator embeds `[src:<id>]` markers; the cite
module extracts per-claim source ids. The test asserts BOTH the mechanical
property (markers resolve to real cards) AND the semantic property (a claim
with no marker is flagged ungrounded, so flaky/unverified text never ships
silently). This test is deterministic under SIMULATE=1.
"""
from __future__ import annotations

from typing import Any

import pytest

from services.nexus_bridge.cite import grounding_for_claims, split_claims


@pytest.mark.parametrize(
    "query",
    [
        "q3 revenue forecast",
        "brightline logistics lead status",
        "o365 adoption issues",
    ],
)
def test_every_claim_is_grounded(pipeline: Any, query: str) -> None:
    """For golden queries every sentence either carries a resolvable [src:…]
    marker or is a benign preamble (greeting/transition) — never a factual
    claim without a source card."""
    answer = pipeline.answer(query, tenant_id="tenant-1")
    assert answer.sources, "no sources — grounding test is meaningless"

    card_ids = {c.id for c in answer.sources}
    claims = grounding_for_claims(answer.answer, answer.sources)
    assert claims, "answer produced no claims — generator misbehaved"

    # substantive sentences (non-preamble) must be grounded
    preamble_words = {"here", "based", "above", "sources", "summary", "in", "the"}
    for claim in claims:
        if not claim.get("grounded"):
            # allow short transitional sentences that state no facts
            words = set(claim["claim"].lower().split())
            if len(words - preamble_words) <= 1:
                continue
            pytest.fail(f"UNGROUNDED CLAIM: {claim['claim']!r} in answer to {query!r}")

        # every marked source must actually exist among the cards
        for src in claim["source_ids"]:
            assert src in card_ids, (
                f"claim cites {src!r} but no such source card for {query!r}; "
                f"cards: {sorted(card_ids)!r}"
            )


def test_grounding_helper_contract() -> None:
    """Unit test of the grounding extractor itself so regressions in cite.py
    can't hide behind the pipeline's happy path."""
    cards = [
        _card("d1", "sharepoint"),
        _card("d2", "dataverse"),
    ]
    claims = grounding_for_claims(
        "Q3 revenue is 1.2M [src:d1]. Brightline is our top lead [src:d2]. "
        "This summary is based on the sources above.",
        cards,
    )
    assert claims[0]["grounded"] and claims[0]["source_ids"] == ["d1"]
    assert claims[1]["grounded"] and claims[1]["source_ids"] == ["d2"]
    # trailing meta-sentence about the sources themselves needs no card
    assert claims[-1]["grounded"] is False
    assert split_claims("One [src:a]. Two [src:b].") == ["One [src:a].", "Two [src:b]."]


def _card(cid: str, source: str) -> Any:
    """Minimal SourceCard-like object satisfying cite.py's attribute reads —
    built from the real class so the test never drifts from the schema."""
    from services.nexus_bridge.cite import SourceCard

    return SourceCard(id=cid, title="t", source=source, url=f"https://x/{cid}",
                      snippet="snippet", scope="sales", rank=1)
