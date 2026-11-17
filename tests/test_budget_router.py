"""
test_budget_router.py — multi-LLM routing with budgets (PRD F6, §5.3, §10.4):
  * per-model monthly budget + hard cap enforced by BudgetLedger,
  * graceful fallback down the pool chain when the preferred model is over
    budget,
  * BudgetExhausted → retrieval-only degradation (never a 500),
  * admin override is the ONLY sanctioned breach path,
  * every answer carries its cost (F7 footer truth).
The test drives the REAL Router — the same object admin/usage pages read.
Owner: SHIVAM ITCS · Doctrine: budgets are data-plane truth (usage_ledger),
not UI cosmetics.
"""
from __future__ import annotations

import pytest

from services.ai_router.engine import (
    BudgetExhausted,
    BudgetLedger,
    ModelSpec,
    PoolSpec,
    Router,
    default_router,
)


def _make_router(chain: tuple[str, ...]) -> Router:
    """Build a router whose pool chain contains ONLY sim models so no network
    is ever touched (SIM_POOLS doctrine: simulate first, providers later)."""
    specs: dict[str, ModelSpec] = {
        "sim/a": ModelSpec(
            id="sim/a", pool="chat", display_name="Mock A",
            monthly_budget_usd=1.0, hard_cap_usd=1.5,
            cost_per_1k_in=0.001, cost_per_1k_out=0.002, max_tokens=256, sim=True,
        ),
        "sim/b": ModelSpec(
            id="sim/b", pool="chat", display_name="Mock B",
            monthly_budget_usd=1.0, hard_cap_usd=1.5,
            cost_per_1k_in=0.001, cost_per_1k_out=0.002, max_tokens=256, sim=True,
        ),
    }
    return Router(
        registry=specs,
        pools={"chat": PoolSpec("chat", chain)},
        ledger=BudgetLedger(),
        provider=lambda spec: _StubProvider(),
    )


class _StubProvider:
    """Deterministic completion stub — no LLM, no network (SIMULATE doctrine)."""

    def complete(self, prompt: str, max_tokens: int = 256) -> dict:
        return {"text": f"stub:{prompt[:40]}", "tokens_in": 10, "tokens_out": 20, "cost_usd": 0.002}


def test_fallback_when_preferred_model_over_budget() -> None:
    """Preferred model's monthly budget exhausted → router walks the chain and
    returns the next affordable model (PRD F6 rule 3)."""
    router = _make_router(chain=("sim/a", "sim/b"))

    # burn sim/a's entire monthly budget: spent(1.0) >= monthly(1.0)
    router.ledger.record("sim/a", 500, 500, 1.0)

    chosen = router.route("chat")
    assert chosen.id == "sim/b", "must fall back to sim/b, not route the broke model"


def test_hard_cap_exhausts_pool_gracefully() -> None:
    """All models over budget → BudgetExhausted with a degradation message
    (PRD §7: answer degrades to retrieval-only, never a 500)."""
    router = _make_router(chain=("sim/a", "sim/b"))
    # hard caps: both at 1.5 — push past with one big spend
    router.ledger.record("sim/a", 1000, 1000, 2.0)
    router.ledger.record("sim/b", 1000, 1000, 2.0)

    with pytest.raises(BudgetExhausted) as excinfo:
        router.route("chat")
    assert "degrading" in str(excinfo.value), "message must explain the degradation"


def test_admin_override_is_sanctioned_breach() -> None:
    """Admin forced model wins even over budget (PRD §5.3). The override is
    BUDGET-CONSCIOUS by construction: admin panel shows the ledger snapshot
    beside the force button."""
    router = _make_router(chain=("sim/a",))
    router.ledger.record("sim/a", 1000, 1000, 9.0)  # way over cap

    router.set_override("chat", "sim/a")
    chosen = router.route("chat")  # override path checks `enabled`, not budget
    assert chosen.id == "sim/a"

    router.set_override("chat", None)  # clear → budget guard resumes
    with pytest.raises(BudgetExhausted):
        router.route("chat")


def test_every_answer_carries_cost_and_traceable_spend() -> None:
    """complete() returns cost + cumulative spend so the UI footer (F7) is
    always truthful, and the ledger snapshot feeds the admin usage page."""
    router = _make_router(chain=("sim/a",))
    out = router.complete("chat", "q3 revenue forecast?")

    assert out["model"] == "sim/a"
    assert out["cost_usd"] >= 0
    assert out["tokens_in"] > 0 and out["tokens_out"] > 0
    assert out["cumulative_model_spend"] == pytest.approx(0.002, abs=1e-6)

    snap = router.ledger.snapshot()
    assert "sim/a" in snap
    assert snap["sim/a"]["spent_usd"] == pytest.approx(out["cumulative_model_spend"], abs=1e-6)
    assert snap["sim/a"]["monthly_budget_usd"] == 1.0
    assert snap["sim/a"]["hard_cap_usd"] == 1.5
    assert snap["sim/a"]["tokens_in"] == out["tokens_in"]


def test_set_budget_structural_replace() -> None:
    """Admin budget edit replaces the frozen spec structurally (frozen
    dataclass), and the ledger sees the new numbers immediately."""
    router = _make_router(chain=("sim/a",))
    router.set_budget("sim/a", monthly=0.05, hard_cap=0.06)

    spec = router.registry["sim/a"]
    assert spec.monthly_budget_usd == 0.05 and spec.hard_cap_usd == 0.06

    # two 0.05 spends → spent 0.10 >= cap 0.06 → budget guard trips
    router.ledger.record("sim/a", 100, 100, 0.05)
    router.ledger.record("sim/a", 100, 100, 0.05)
    assert router.ledger.within_budget("sim/a") is False


def test_default_router_sim_mode_never_touches_network() -> None:
    """SIMULATE doctrine: default_router(simulate=True) routes sim-first and
    completes with the deterministic SimLLM — zero external calls."""
    router = default_router(simulate=True)
    chosen = router.route("chat")
    assert chosen.id == "sim/sim-chat"
    out = router.complete("cheap-bound", "digest this week")
    assert out["model"].startswith("sim/")
    assert out["text"], "sim provider returns deterministic text"
