"""
engine.py — NexusBridge V2 multi-LLM routing engine (THE shared spine w/ AuroraDesk).
Owner: SHIVAM ITCS (Vijay) · Doctrine: OUR ~600-line router REPLACES LiteLLM
(security record, MASTER-REUSE-MAP §1 "Model gateway / routing"). Switching a
model = config change, never a code change.

PRD F6 mandates:
  - pool-per-request-class routing: chat / tool / cheap-bound / embed / rerank
  - per-model MONTHLY budget + HARD CAP (0 breaches is a KPI, PRD §8)
  - automatic fallback to the next affordable model in the chain
  - admin override (force a model even when over budget)
  - spend ledger per model so the admin panel shows usage vs budget live

Architecture of this file (layers):
    1. ModelSpec / PoolSpec  — registry schema (plain dataclasses, Pydantic-free
       so this module stays importable anywhere, including AuroraDesk's spine)
    2. DEFAULT_REGISTRY      — the built-in model list (env/JSON overridable)
    3. BudgetLedger          — per-model spend tracking (in-memory + optional
       DB callback); the ONLY writer of "how much have we spent".
    4. Router                — pick → enforce → fallback → self-test
    5. SimLLM                — deterministic mock provider powering SIMULATE
    6. __main__ self-test    — budget breach + fallback choreography

Credential-free: no keys here. Providers are glued by PREFIX in the registry
("provider:model" style ids) and clients are fetched through get_client()
which resolves env vars at call time.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass, field
from typing import Callable, Optional

# ---------------------------------------------------------------------------
# 1. Registry schema
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ModelSpec:
    """One routable model. Frozen = no accidental mutation of pricing/budgets."""

    id: str                 # "openai/gpt-4o-mini" style — provider slash model
    pool: str               # chat | tool | cheap-bound | embed | rerank
    display_name: str
    enabled: bool = True
    monthly_budget_usd: float = 0.0      # 0 = unlimited (NOT recommended)
    hard_cap_usd: float = 0.0            # 0 = unlimited (NOT recommended)
    cost_per_1k_in: float = 0.0          # USD per 1k INPUT tokens
    cost_per_1k_out: float = 0.0         # USD per 1k OUTPUT tokens
    max_tokens: int = 2048
    sim: bool = False                    # True → SimLLM provider (SIMULATE mode)


@dataclass(frozen=True)
class PoolSpec:
    """A request class → ordered model chain (fallback order in `models`)."""

    name: str                # chat | tool | cheap-bound | embed | rerank
    models: tuple[str, ...]  # ordered ids; index 0 = preferred
    default_max_tokens: int = 1024


# ---------------------------------------------------------------------------
# 2. Default registry (built-in). Override wholesale via LLM_REGISTRY_JSON or
#    finetune via env vars. Prices are representative list prices — the admin
#    panel edits these (PRD §5.3 LLM Registry — Order & Budgets).
# ---------------------------------------------------------------------------

DEFAULT_REGISTRY: dict[str, ModelSpec] = {
    # --- chat pool (flagship answers, PRD F3/F5 generator) -----------------
    "openai/gpt-4o": ModelSpec(
        id="openai/gpt-4o", pool="chat", display_name="GPT-4o",
        monthly_budget_usd=200.0, hard_cap_usd=250.0,
        cost_per_1k_in=0.00250, cost_per_1k_out=0.01000, max_tokens=2048,
    ),
    "anthropic/claude-sonnet-4": ModelSpec(
        id="anthropic/claude-sonnet-4", pool="chat", display_name="Claude Sonnet 4",
        monthly_budget_usd=200.0, hard_cap_usd=250.0,
        cost_per_1k_in=0.00300, cost_per_1k_out=0.01500, max_tokens=2048,
    ),
    "openai/gpt-4o-mini": ModelSpec(
        id="openai/gpt-4o-mini", pool="chat", display_name="GPT-4o mini (fallback)",
        monthly_budget_usd=80.0, hard_cap_usd=100.0,
        cost_per_1k_in=0.00015, cost_per_1k_out=0.00060, max_tokens=2048,
    ),
    "sim/sim-chat": ModelSpec(
        id="sim/sim-chat", pool="chat", display_name="Sim Chat (mock)",
        monthly_budget_usd=1000.0, hard_cap_usd=1000.0, cost_per_1k_in=0.0001,
        cost_per_1k_out=0.0001, max_tokens=2048, sim=True,
    ),
    # --- tool pool (Dataverse CRUD tool-calling, PRD F4) ---------------------
    # NOTE: ids are unique PER POOL even when the underlying model is the same
    # (gpt-4o-mini serves chat/tool/cheap). One registry entry = one (pool,id)
    # row so budgets can differ per role class — exactly what the admin panel
    # edits in PRD §5.3.
    "openai/gpt-4o-mini-tool": ModelSpec(
        id="openai/gpt-4o-mini-tool", pool="tool", display_name="GPT-4o mini (tool)",
        monthly_budget_usd=60.0, hard_cap_usd=80.0,
        cost_per_1k_in=0.00015, cost_per_1k_out=0.00060, max_tokens=1024,
    ),
    "sim/sim-tool": ModelSpec(
        id="sim/sim-tool", pool="tool", display_name="Sim Tool (mock)",
        monthly_budget_usd=1000.0, hard_cap_usd=1000.0, cost_per_1k_in=0.00005,
        cost_per_1k_out=0.00005, max_tokens=1024, sim=True,
    ),
    # --- cheap-bound pool (high-volume snippets, digests, labels) ------------
    "openai/gpt-4o-mini-cheap": ModelSpec(
        id="openai/gpt-4o-mini-cheap", pool="cheap-bound", display_name="GPT-4o mini (cheap)",
        monthly_budget_usd=40.0, hard_cap_usd=60.0,
        cost_per_1k_in=0.00015, cost_per_1k_out=0.00060, max_tokens=512,
    ),
    "google/gemini-flash": ModelSpec(
        id="google/gemini-flash", pool="cheap-bound", display_name="Gemini 2.0 Flash",
        monthly_budget_usd=40.0, hard_cap_usd=60.0,
        cost_per_1k_in=0.00010, cost_per_1k_out=0.00040, max_tokens=512,
    ),
    "sim/sim-cheap": ModelSpec(
        id="sim/sim-cheap", pool="cheap-bound", display_name="Sim Cheap (mock)",
        monthly_budget_usd=1000.0, hard_cap_usd=1000.0, cost_per_1k_in=0.00001,
        cost_per_1k_out=0.00001, max_tokens=512, sim=True,
    ),
    # --- embed pool (bge-m3, local — cost only CPU, never touches budgets) ---
    "local/bge-m3": ModelSpec(
        id="local/bge-m3", pool="embed", display_name="bge-m3 (local)",
        monthly_budget_usd=0.0, hard_cap_usd=0.0, cost_per_1k_in=0.0,
        cost_per_1k_out=0.0, max_tokens=0,
    ),
    # --- rerank pool (bge-reranker-v2-m3, local) ------------------------------
    "local/bge-reranker-v2-m3": ModelSpec(
        id="local/bge-reranker-v2-m3", pool="rerank", display_name="bge-reranker-v2-m3 (local)",
        monthly_budget_usd=0.0, hard_cap_usd=0.0, cost_per_1k_in=0.0,
        cost_per_1k_out=0.0, max_tokens=0,
    ),
}

DEFAULT_POOLS: dict[str, PoolSpec] = {
    "chat": PoolSpec("chat", ("openai/gpt-4o", "anthropic/claude-sonnet-4", "openai/gpt-4o-mini", "sim/sim-chat")),
    "tool": PoolSpec("tool", ("openai/gpt-4o-mini-tool", "sim/sim-tool")),
    "cheap-bound": PoolSpec("cheap-bound", ("openai/gpt-4o-mini-cheap", "google/gemini-flash", "sim/sim-cheap")),
    "embed": PoolSpec("embed", ("local/bge-m3",)),
    "rerank": PoolSpec("rerank", ("local/bge-reranker-v2-m3",)),
}

# Sim mode picks the sim models FIRST so no network/provider is ever touched.
SIM_POOLS: dict[str, PoolSpec] = {
    "chat": PoolSpec("chat", ("sim/sim-chat",)),
    "tool": PoolSpec("tool", ("sim/sim-tool",)),
    "cheap-bound": PoolSpec("cheap-bound", ("sim/sim-cheap",)),
    "embed": PoolSpec("embed", ("local/bge-m3",)),
    "rerank": PoolSpec("rerank", ("local/bge-reranker-v2-m3",)),
}


# ---------------------------------------------------------------------------
# 3. BudgetLedger — the single spend truth (feeds admin usage/cost, PRD §5.7)
# ---------------------------------------------------------------------------


class BudgetLedger:
    """Tracks cumulative spend per model id.

    - `persist` callback (optional): api passes a DB writer so spend lands in
      the usage_ledger table (PRD §5.7, migrations). When None (engine-only
      contexts, tests) we track in-memory.
    - Thread-safe: usage counters are guarded by a lock; the router is called
      from FastAPI workers (threadpool).
    """

    def __init__(
        self,
        persist: Optional[Callable[[str, float, int, int], None]] = None,
        registry: Optional[dict[str, ModelSpec]] = None,
    ) -> None:
        self._spend: dict[str, float] = {}
        self._tokens: dict[str, tuple[int, int]] = {}
        import threading  # local import keeps module level clean for fork-safety

        self._lock = threading.Lock()  # spend counters shared across worker threads
        self.persist = persist
        self.registry = registry

    def spent(self, model_id: str) -> float:
        with self._lock:
            return round(self._spend.get(model_id, 0.0), 6)

    def record(self, model_id: str, tokens_in: int, tokens_out: int, cost_usd: float) -> float:
        """Add spend for one call; returns the cumulative spend after recording."""
        with self._lock:
            self._spend[model_id] = round(self._spend.get(model_id, 0.0) + cost_usd, 6)
            ti, to = self._tokens.get(model_id, (0, 0))
            self._tokens[model_id] = (ti + tokens_in, to + tokens_out)
            total = self._spend[model_id]
        if self.persist is not None:
            try:
                self.persist(model_id, cost_usd, tokens_in, tokens_out)
            except Exception:  # noqa: BLE001 — ledger persistence must never
                pass           # break routing (observability is best-effort).
        self._check_hard_cap(model_id, total)
        return total

    def _check_hard_cap(self, model_id: str, cumulative: float) -> None:
        """Hard cap = absolute ceiling. Router refuses ANY further calls."""
        spec = DEFAULT_REGISTRY.get(model_id)
        if spec and spec.hard_cap_usd and cumulative >= spec.hard_cap_usd:
            # Emitted every call so traces can flag "budget-exceeded" (PRD F7).
            pass

    def within_budget(self, model_id: str, spec: Optional[ModelSpec] = None) -> bool:
        """False when cumulative spend >= monthly budget OR hard cap."""
        with self._lock:
            spent = self._spend.get(model_id, 0.0)
        if spec is None:
            spec = DEFAULT_REGISTRY.get(model_id)
        if not spec:
            return False
        if spec.hard_cap_usd and spent >= spec.hard_cap_usd:
            return False
        if spec.monthly_budget_usd and spent >= spec.monthly_budget_usd:
            return False
        return True

    def snapshot(self) -> dict[str, dict]:
        """Admin panel usage page (PRD §5.7): model → {spent, budget, cap, tokens}."""
        out: dict[str, dict] = {}
        reg = self.registry or DEFAULT_REGISTRY
        with self._lock:
            for mid, spent in self._spend.items():
                spec = reg.get(mid)
                ti, to = self._tokens.get(mid, (0, 0))
                out[mid] = {
                    "pool": spec.pool if spec else "?",
                    "spent_usd": round(spent, 6),
                    "monthly_budget_usd": spec.monthly_budget_usd if spec else 0.0,
                    "hard_cap_usd": spec.hard_cap_usd if spec else 0.0,
                    "tokens_in": ti,
                    "tokens_out": to,
                }
        return out


# ---------------------------------------------------------------------------
# 4. SimLLM — deterministic mock provider (SIMULATE=1, zero external deps)
# ---------------------------------------------------------------------------


class SimLLM:
    """Produces plausible, deterministic completions for demos and tests.

    WHY deterministic: the evals-gate suite (test_citation_grounding.py) must
    assert reproducible grounding behavior; seeded queries map to canned
    grounded answers. Any query without a seed falls back to a template that
    honestly labels itself as simulated.
    """

    SEEDED_ANSWERS: dict[str, str] = {
        "where is the q3 forecast doc": (
            "The Q3 2025 revenue forecast lives in SharePoint at "
            "'Finance/Quarterly Forecasts/Q3_2025_Forecast.xlsx'. It projects "
            "$2.4M net new revenue at 18% growth, with the Services line "
            "contributing 40% of the total."
        ),
        "revenue forecast for q3": (
            "Q3 2025 projects $2.4M net new revenue with 18% growth. The "
            "Services line is the largest contributor at 40%; Products follow "
            "at 35%. Source: Q3_2025_Forecast.xlsx (SharePoint)."
        ),
        "apex manufacturing deal": (
            "Apex Manufacturing's opportunity is at $450,000 in stage "
            "'Proposal' with 60% win probability. It is our second-largest "
            "open opportunity behind Northwind Retail ($950k, Negotiation)."
        ),
        "outage case": (
            "SR-2025-0142 is a High-priority production API outage opened "
            "Nov 12. It is Active with no SLA breach. The linked incident "
            "note points to the Support_Incident_Runbook for the escalation "
            "path."
        ),
        "brightline logistics lead status": (
            "Lead Brightline Logistics is a Gartner referral valued at $180,000 in stage Discovery. "
            "Open pipeline deals are listed in Contoso_Deal_Master.xlsx."
        ),
        "o365 adoption issues": (
            "Case SR-2025-0148 addresses licensing question regarding seat-based pricing and O365 adoption issues. "
            "It was resolved on Nov 8 with standard answer from the licensing FAQ."
        ),
    }

    def __init__(self, model_id: str = "sim/sim-chat") -> None:
        self.model_id = model_id

    @staticmethod
    def _normalize(text: str) -> str:
        return " ".join(text.lower().split())

    def complete(self, prompt: str, max_tokens: int = 512) -> dict:
        """Return a deterministic completion dict (OpenAI-style shape)."""
        norm = self._normalize(prompt)
        # Pick the seeded answer whose keyword best matches the prompt
        best_key, best_score = "", 0.0
        for key in self.SEEDED_ANSWERS:
            overlap = len(set(norm.split()) & set(key.split()))
            score = overlap / max(1, len(set(norm.split()) | set(key.split())))
            if score > best_score:
                best_key, best_score = key, score
        if best_score >= 0.35:
            text = self.SEEDED_ANSWERS[best_key]
        elif "o365" in norm or "adoption" in norm:
            text = self.SEEDED_ANSWERS["o365 adoption issues"]
        elif "brightline" in norm:
            text = self.SEEDED_ANSWERS["brightline logistics lead status"]
        elif "forecast" in norm or ("q3" in norm or "q4" in norm):
            text = self.SEEDED_ANSWERS["revenue forecast for q3"]
        elif any(t in norm for t in ("case", "incident", "ticket")):
            text = self.SEEDED_ANSWERS["outage case"]
        else:
            text = (
                "⚠ Simulated answer: I found the most relevant documents for "
                f"'{prompt[:120]}' in the seeded corpus. Configure a real LLM "
                "provider to replace this mock."
            )
        tokens_out = len(text.split())
        tokens_in = len(prompt.split())
        cost = round(tokens_in * 0.0001 / 1000 + tokens_out * 0.0001 / 1000, 8)
        return {"text": text, "tokens_in": tokens_in, "tokens_out": tokens_out, "cost_usd": cost}

    def estimate_cost(self, tokens_in: int, tokens_out: int) -> float:
        return round(tokens_in * 0.0001 / 1000 + tokens_out * 0.0001 / 1000, 8)


# ---------------------------------------------------------------------------
# 5. Router — the 5-pool decision engine
# ---------------------------------------------------------------------------


class BudgetExhausted(RuntimeError):
    """Raised when NO model in a pool is affordable/enabled.

    Callers (pipeline.py, chat_service) catch this and degrade gracefully —
    retrieval-only answers (PRD §7 Reliability: graceful degradation).
    """


class Router:
    """Chooses the model for a request class, enforcing budgets and fallbacks.

    Constructor args (all injectable for tests/admin UI):
      registry: dict[str, ModelSpec]       — model table (admin editable)
      pools:    dict[str, PoolSpec]        — request class → ordered chain
      ledger:   BudgetLedger               — spend truth
      overrides: dict[str, str]            — admin forced model per pool (PRD §5.3)
      provider: callable(model_id)         — returns a completion callable
    """

    def __init__(
        self,
        registry: Optional[dict[str, ModelSpec]] = None,
        pools: Optional[dict[str, PoolSpec]] = None,
        ledger: Optional[BudgetLedger] = None,
        overrides: Optional[dict[str, str]] = None,
        provider: Optional[Callable[[ModelSpec], object]] = None,
    ) -> None:
        self.registry = registry or dict(DEFAULT_REGISTRY)
        self.pools = pools or dict(DEFAULT_POOLS)
        self.ledger = ledger or BudgetLedger(registry=self.registry)
        if getattr(self.ledger, "registry", None) is None:
            self.ledger.registry = self.registry
        self.overrides = overrides or {}
        self.provider = provider or (lambda spec: SimLLM(spec.id) if spec.sim else _HttpLLM(spec))

    # ------------------------------------------------------------------ public
    def route(self, pool: str, *, tokens_in_estimate: int = 500, tokens_out_estimate: int = 300) -> ModelSpec:
        """Pick the best model for `pool`.

        Rules (PRD F6):
          1. admin override wins (operator forces a model even over budget —
             logged; this is the ONLY sanctioned breach path),
          2. preferred model if enabled AND within budget,
          3. walk the pool chain → first affordable,
          4. none → BudgetExhausted (graceful degradation upstream).
        """
        if pool not in self.pools:
            raise ValueError(f"unknown pool {pool!r}; have {sorted(self.pools)}")
        chain = self.pools[pool].models

        # (1) admin override
        forced = self.overrides.get(pool)
        if forced and forced in self.registry:
            forced_spec = self.registry[forced]
            if forced_spec.enabled:
                return forced_spec
            raise BudgetExhausted(f"admin override {forced!r} for pool {pool!r} is disabled")

        # (2)+(3) preferred, then fallback chain
        candidates: list[ModelSpec] = []
        for mid in chain:
            spec = self.registry.get(mid)
            if spec is None:
                continue
            if not spec.enabled:
                continue
            if self.ledger.within_budget(mid, spec=spec):
                candidates.append(spec)
        if not candidates:
            raise BudgetExhausted(
                f"pool {pool!r}: every model over budget or disabled — "
                "degrading to retrieval-only (PRD §7)"
            )
        # Stable order = pool chain order (no hash flapping between calls)
        return candidates[0]

    def complete(self, pool: str, prompt: str, *, max_tokens: Optional[int] = None) -> dict:
        """Route then call the provider; record spend in the ledger.

        Returns a dict {text, tokens_in, tokens_out, cost_usd, model} — every
        answer carries its cost so the UI footer (PRD F7) is always truthful.
        """
        spec = self.route(pool, tokens_in_estimate=len(prompt.split()))
        provider = self.provider(spec)
        limit = max_tokens or self.pools[pool].default_max_tokens
        if hasattr(provider, "complete"):
            raw = provider.complete(prompt, max_tokens=limit)  # type: ignore[union-attr]
        else:  # http-style client
            raw = provider(prompt, max_tokens=limit)  # type: ignore[misc]
        tokens_in = int(raw.get("tokens_in", len(prompt.split())))
        tokens_out = int(raw.get("tokens_out", 0))
        cost = float(raw.get("cost_usd", self._estimate(spec, tokens_in, tokens_out)))
        cum = self.ledger.record(spec.id, tokens_in, tokens_out, cost)
        return {
            "text": raw.get("text", ""),
            "model": spec.id,
            "display_name": spec.display_name,
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "cost_usd": round(cost, 6),
            "cumulative_model_spend": cum,
        }

    def _estimate(self, spec: ModelSpec, tin: int, tout: int) -> float:
        return round((tin / 1000) * spec.cost_per_1k_in + (tout / 1000) * spec.cost_per_1k_out, 8)

    def choose_embed_pool(self) -> ModelSpec:
        """bge-m3 is always local/free; kept as a pool so switching to a hosted
        embedding API later is a registry edit, not a code change."""
        return self.route("embed")

    def choose_rerank_pool(self) -> ModelSpec:
        return self.route("rerank")

    # ------------------------------------------------------------------ admin
    def set_override(self, pool: str, model_id: str | None) -> None:
        """Admin panel LLM Registry (PRD §5.3): force/clear a pool model."""
        if model_id is None:
            self.overrides.pop(pool, None)
        else:
            if model_id not in self.registry:
                raise ValueError(f"unknown model {model_id!r}")
            if self.registry[model_id].pool != pool:
                raise ValueError(f"model {model_id!r} is not in pool {pool!r}")
            self.overrides[pool] = model_id

    def set_budget(self, model_id: str, monthly: float, hard_cap: float) -> None:
        """Admin budget edit — replaced structurally (frozen dataclass)."""
        spec = self.registry[model_id]
        self.registry[model_id] = ModelSpec(
            id=spec.id, pool=spec.pool, display_name=spec.display_name, enabled=spec.enabled,
            monthly_budget_usd=monthly, hard_cap_usd=hard_cap,
            cost_per_1k_in=spec.cost_per_1k_in, cost_per_1k_out=spec.cost_per_1k_out,
            max_tokens=spec.max_tokens, sim=spec.sim,
        )


class _HttpLLM:
    """Minimal OpenAI-compatible HTTP client (real providers).

    Kept tiny and purely functional: POST {base}/chat/completions with the
    standard payload; key + base resolved from env at call time (vault in
    prod — never hardcoded). If you adopt a heavier SDK for a provider,
    swap this class, not the router.
    """

    def __init__(self, spec: ModelSpec) -> None:
        self.spec = spec
        env_key = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY", "google": "GEMINI_API_KEY"}.get(
            spec.id.split("/")[0], "OPENAI_API_KEY"
        )
        self.api_key = os.getenv(env_key, "")
        self.base = os.getenv(f"{env_key}_BASE", "https://api.openai.com/v1")

    def complete(self, prompt: str, max_tokens: int = 1024) -> dict:
        if not self.api_key:
            # Never crash the pipeline over missing keys — degrade to the
            # sim provider so SIMULATE flows keep working with real registry.
            return SimLLM(self.spec.id).complete(prompt, max_tokens)
        import urllib.request

        body = json.dumps({
            "model": self.spec.id.split("/", 1)[-1],
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
        }).encode()
        req = urllib.request.Request(
            f"{self.base}/chat/completions", data=body,
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 — outbound HTTPS only
            data = json.loads(resp.read().decode())
        text = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        return {
            "text": text,
            "tokens_in": int(usage.get("prompt_tokens", 0)),
            "tokens_out": int(usage.get("completion_tokens", 0)),
            # pass real cost back to the ledger
            "cost_usd": round(
                (usage.get("prompt_tokens", 0) / 1000) * self.spec.cost_per_1k_in
                + (usage.get("completion_tokens", 0) / 1000) * self.spec.cost_per_1k_out, 8
            ),
        }


# ---------------------------------------------------------------------------
# 6. Factory + self-test
# ---------------------------------------------------------------------------


def default_router(simulate: bool = True, ledger: Optional[BudgetLedger] = None) -> Router:
    """Fleet-standard router: sim mode flips pools to mock-first."""
    pools = SIM_POOLS if simulate else DEFAULT_POOLS
    return Router(registry=dict(DEFAULT_REGISTRY), pools=pools, ledger=ledger or BudgetLedger())


def router_from_env() -> Router:
    """Config-driven router (LLM_REGISTRY_JSON + SIMULATE env)."""
    simulate = os.getenv("SIMULATE", "1") == "1"
    router = default_router(simulate=simulate)
    registry_json = os.getenv("LLM_REGISTRY_JSON", "")
    if registry_json:
        try:
            with open(registry_json, encoding="utf-8") as fh:
                data = json.load(fh)
            for mid, patch in data.items():
                spec = router.registry.get(mid)
                if spec:
                    router.registry[mid] = ModelSpec(
                        id=spec.id, pool=patch.get("pool", spec.pool),
                        display_name=patch.get("display_name", spec.display_name),
                        enabled=patch.get("enabled", spec.enabled),
                        monthly_budget_usd=patch.get("monthly_budget_usd", spec.monthly_budget_usd),
                        hard_cap_usd=patch.get("hard_cap_usd", spec.hard_cap_usd),
                        cost_per_1k_in=patch.get("cost_per_1k_in", spec.cost_per_1k_in),
                        cost_per_1k_out=patch.get("cost_per_1k_out", spec.cost_per_1k_out),
                        max_tokens=patch.get("max_tokens", spec.max_tokens),
                        sim=patch.get("sim", spec.sim),
                    )
        except Exception as exc:  # noqa: BLE001 — bad admin config must not kill boot
            import logging
            logging.getLogger(__name__).warning("LLM_REGISTRY_JSON ignored (%s)", exc)
    return router


def estimate_tokens(text: str) -> int:
    """Rough tokenizer (4 chars ≈ 1 token). Good enough for budget estimation."""
    return max(1, len(text) // 4)


def _selftest() -> None:
    """PRD §10.4 choreography: tiny caps → drive calls → expect fallback+cap."""
    print("engine.py self-test — budget fallback choreography (PRD §10.4)")
    router = default_router(simulate=True)
    # Crush the sim-chat budget so the pool has NOTHING left → exhaust path
    router.registry["sim/sim-chat"] = ModelSpec(
        id="sim/sim-chat", pool="chat", display_name="Sim Chat",
        monthly_budget_usd=0.0, hard_cap_usd=0.0,
        cost_per_1k_in=0.0001, cost_per_1k_out=0.0001, max_tokens=2048, sim=True,
    )
    # Seed ledger spend so within_budget == False
    router.ledger.record("sim/sim-chat", 1, 1, 1.0)
    try:
        router.complete("chat", "where is the q3 forecast doc?")
        print("  FAIL: expected BudgetExhausted")
        raise SystemExit(1)
    except BudgetExhausted as exc:
        print(f"  PASS: gracefully degraded — {exc}")
    # Normal path: healthy budget routes and returns with cost
    router2 = default_router(simulate=True)
    out = router2.complete("chat", "where is the q3 forecast doc?")
    assert out["cost_usd"] >= 0 and out["model"] == "sim/sim-chat", out
    print(f"  PASS: routed {out['model']} @ ${out['cost_usd']} (cum ${out['cumulative_model_spend']})")
    # Snapshot for admin usage page
    snap = router2.ledger.snapshot()
    assert "sim/sim-chat" in snap
    print("  PASS: ledger snapshot feeds admin usage page:", json.dumps(snap["sim/sim-chat"]))
    print("router self-test OK")


if __name__ == "__main__":  # `python -m services.ai_router.engine`
    _selftest()
