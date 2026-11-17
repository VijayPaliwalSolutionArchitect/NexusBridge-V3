"""
fuse.py — Reciprocal Rank Fusion of the retrieval legs (PRD §6.1 "fuse RRF").
Owner: SHIVAM ITCS · Doctrine: RRF is the industry-standard late fusion that
needs no score calibration across heterogeneous rankers — we adopt the
algorithm, own the wiring.

RRF formula (Cormack et al. 2009):
    score(d) = Σ_leg 1 / (k + rank_leg(d))
    k = 60 (standard). Rank boost: RRF is immune to score scale by design,
    so BM25 (0..∞) and bge-m3 cosine (0..1) and connector rank (0..1) all
    fuse fairly.

Optional per-source boost: plan.boosts multiply the LEG's contribution so
entity questions can nudge Dataverse records ahead of static docs (done in
the leg-scoring step below, not by fudging RRF).
"""
from __future__ import annotations

from dataclasses import dataclass

from services.nexus_bridge.retriever import SourceHit

RRF_K = 60  # the standard constant; higher → more forgiving to low ranks


def rrf_merge(legs: dict[str, list[SourceHit]], boosts: dict[str, float] | None = None) -> list[SourceHit]:
    """Fuse multiple ranked lists, each tagged by leg name.

    Args:
        legs:   {"graph": [...], "dataverse": [...], "vector": [...]} — runner-up
                ordering matters (rank position), NOT raw scores.
        boosts: optional {"graph": 1.15, ...} per-source multipliers applied
                to the leg's RRF contribution (plan.boosts from the planner).

    Returns: fused list sorted by fused score descending, with each hit's
    .score set to the fused RRF value and .evidence appended with the
    {"leg", "rrf_contribution"} entries (trace footer shows the fuse step).
    """
    boosts = boosts or {}
    fused: dict[str, tuple[SourceHit, float]] = {}
    contribution: dict[str, list[dict]] = {}

    for leg, items in legs.items():
        boost = boosts.get(leg, 1.0)
        for rank, hit in enumerate(items):  # rank() is 0-based; formula wants 1-based
            rrf = (1.0 / (RRF_K + rank + 1)) * boost
            cur, cur_score = fused.get(hit.id, (hit, 0.0))
            if hit.id not in fused:
                fused[hit.id] = (hit, rrf)
                contribution[hit.id] = [{"leg": leg, "rrf_contribution": round(rrf, 5), "rank": rank + 1}]
            else:
                fused[hit.id] = (cur, cur_score + rrf)
                contribution[hit.id].append({"leg": leg, "rrf_contribution": round(rrf, 5), "rank": rank + 1})

    out: list[SourceHit] = []
    for hit, score in fused.values():
        hit.score = round(score, 5)
        hit.evidence = (hit.evidence or []) + contribution[hit.id]
        out.append(hit)
    # stable sort: fused RRF desc, then id for determinism
    out.sort(key=lambda h: (-h.score, h.id))
    return out
