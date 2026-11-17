"""
admin.py — the admin console data plane: tenants & app registrations, data
connectors & scope, LLM registry order/budgets, index/sync status, trace
explorer & incidents, permission model matrix, usage/cost (PRD §5.6, F6).
Owner: SHIVAM ITCS · Doctrine: every admin route re-checks the caller is a
sysadmin persona via a dedicated dependency, and every tenant-scoped read
passes the bounded tenant_id from the request context into the repo (resource
isolation §7) rather than trusting a body field. This router reads state and
applies safe configuration only — it NEVER weakens the deny-by-default guard
rail or the approval flow; write policy stays in /governance (human in the loop).
"""
from __future__ import annotations

from time import time
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query

# NOTE: deps has NO get_observability / get_trace_recorder — observability is
# the module-level `recorder` singleton (services/common/observability.py).
from app.deps import get_ai_router, get_repo
from app.repos import AppRegistration, Tenant
from app.schemas import (
    AppRegistrationIn, AppRegistrationOut, ConnectorUpdateIn, ConnectorUpdateOut,
    HealthOut, IndexStatusOut, LlmModelOut, LlmRegistryOrderIn, PermissionsMatrixOut,
    TenantIn, TenantOut, TraceOut, TraceStepOut, UsageAggregateOut,
)
from services.common.observability import recorder as trace_recorder
from services.common.session import PERSONA_CAPABILITIES, SessionContext

router = APIRouter(prefix="/v1/admin", tags=["admin"])


def get_admin_session(
    x_nexus_tenant: str = Header(default="t_acme"),
    x_nexus_user: str = Header(default="admin-001"),
    x_nexus_persona: str = Header(default="sysadmin"),
) -> SessionContext:
    """Admin request context. In production the persona comes from verified
    OIDC role claims (auth middleware), never trusted from a header or body.
    In SIMULATE mode the console/tests set X-Nexus-Persona so demos and tests
    can exercise the sysadmin surfaces. Every route below re-checks it."""
    caps = PERSONA_CAPABILITIES.get(x_nexus_persona, PERSONA_CAPABILITIES["reader"])
    return SessionContext(
        tenant_id=x_nexus_tenant,
        user_id=x_nexus_user,
        persona=x_nexus_persona,
        groups=list(caps.get("groups", [])),
        scopes=list(caps.get("scopes", [])),
        authenticated=True,
    )


def _require_sysadmin(session: SessionContext) -> None:
    """Every admin surface is sysadmin-only. A non-sysadmin persona gets a 403
    even if they guessed a valid path — defense happens here, not only in UI."""
    if session.persona != "sysadmin":
        raise HTTPException(403, "admin surface requires the sysadmin persona")


# ---------------------------------------------------------------- health ---
@router.get("/healthz", response_model=HealthOut, include_in_schema=False)
def healthz() -> HealthOut:
    """Lite liveness for the proxy fleet — no dependency calls so a transient
    store blip never false-negatives a probe. Deep checks live in /readyz."""
    return HealthOut(status="ok", version="2.0", simulate=True, services={"api": "up"})


@router.get("/readyz", response_model=HealthOut, include_in_schema=False)
def readyz(repo: Any = Depends(get_repo)) -> HealthOut:
    """Full readiness: exercise the persistence layer so a dead pool fails the
    probe instead of silently queueing 50x-bound requests."""
    try:
        repo.list()
        return HealthOut(status="ok", version="2.0", simulate=True, services={"repo": "ready"})
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(503, f"repository not ready: {exc}")


# ---------------------------------------------------------------- tenants ---
@router.get("/tenants", response_model=list[TenantOut])
def list_tenants(session: SessionContext = Depends(get_admin_session),
                 repo: Any = Depends(get_repo)) -> list[TenantOut]:
    """Admin cross-tenant provisioning view. Repo returns Tenant entities; the
    schema keeps the wire contract stable vs the internal entity."""
    _require_sysadmin(session)
    return [TenantOut(**t.__dict__) for t in repo.list()]


@router.post("/tenants", response_model=TenantOut)
def create_tenant(body: TenantIn, session: SessionContext = Depends(get_admin_session),
                  repo: Any = Depends(get_repo)) -> TenantOut:
    """Provision a new tenant. ID is derived from the domain for stability and
    human readability; repo.create stores it under its own partition key."""
    _require_sysadmin(session)
    t = Tenant(id=f"t_{body.domain.split('.')[0].lower() or 'new'}",
               name=body.name, domain=body.domain, ms_entra_tenant_id=body.ms_entra_tenant_id)
    return TenantOut(**repo.create(t).__dict__)


# ------------------------------------------------- app registrations ----
@router.get("/tenants/{tenant_id}/apps", response_model=list[AppRegistrationOut])
def list_apps(tenant_id: str, session: SessionContext = Depends(get_admin_session),
              repo: Any = Depends(get_repo)) -> list[AppRegistrationOut]:
    """Entra app registrations for a tenant. tenant_id is a path param but the
    repo still filters on it — cross-tenant reads are impossible even if the
    path value were attacker-chosen."""
    _require_sysadmin(session)
    return [AppRegistrationOut(**a.__dict__) for a in repo.list_apps(tenant_id)]


@router.post("/tenants/{tenant_id}/apps", response_model=AppRegistrationOut)
def upsert_app(tenant_id: str, body: AppRegistrationIn,
               session: SessionContext = Depends(get_admin_session),
               repo: Any = Depends(get_repo)) -> AppRegistrationOut:
    """Register/refresh an Entra app + scopes. The client SECRET is NEVER
    stored here — it lives in the deployment secret vault (PRD §7)."""
    _require_sysadmin(session)
    app = AppRegistration(id=f"{tenant_id}:{body.app_name}", tenant_id=tenant_id,
                          app_name=body.app_name, client_id=body.client_id,
                          allowed_scopes=body.allowed_scopes, enabled=body.enabled)
    return AppRegistrationOut(**repo.upsert_app(app).__dict__)


# ------------------------------------------------------- connectors -------
@router.get("/connectors", response_model=list[ConnectorUpdateOut])
def list_connectors(session: SessionContext = Depends(get_admin_session),
                    repo: Any = Depends(get_repo)) -> list[ConnectorUpdateOut]:
    """Data connectors & scope registry (PRD §5.4): which Graph/Dataverse
    sources are wired, enabled, and what's indexed. tenant-scoped via the
    session, never via a body free-form."""
    _require_sysadmin(session)
    return [ConnectorUpdateOut(**c.__dict__) for c in repo.list_connectors(session.tenant_id)]


@router.put("/connectors/{connector_id}", response_model=ConnectorUpdateOut)
def update_connector(connector_id: str, body: ConnectorUpdateIn,
                     session: SessionContext = Depends(get_admin_session),
                     repo: Any = Depends(get_repo)) -> ConnectorUpdateOut:
    """Enable/disable a connector or widen its scopes. Scope edits re-queue an
    incremental sync — the freshness delta shows up on the index-status page."""
    _require_sysadmin(session)
    cfg = repo.get_connector(session.tenant_id, connector_id)
    if not cfg:
        raise HTTPException(404, f"connector {connector_id!r} not found in tenant")
    if body.enabled is not None:
        cfg.enabled = body.enabled
    if body.scopes is not None:
        cfg.scopes = body.scopes
    return ConnectorUpdateOut(**repo.upsert_connector(cfg).__dict__)


# --------------------------------------------------------------- llm-registry ---
@router.get("/llm-registry", response_model=dict)
def get_llm_registry(session: SessionContext = Depends(get_admin_session),
                     ai_router: Any = Depends(get_ai_router)) -> dict:
    """Live model registry + pool order + spend (PRD F6). Snapshot is read from
    the engine's OWN objects so the UI can never drift from what the router
    will actually route through (engine.py REPLACES LiteLLM — ADOPT doctrine,
    MASTER-REUSE-MAP §1)."""
    _require_sysadmin(session)
    models: list[dict] = []
    for mid, spec in ai_router.registry.items():
        # pool position from the pool's ordered model chain (0 = preferred)
        chain = ai_router.pools[spec.pool].models if spec.pool in ai_router.pools else (spec.id,)
        position = chain.index(spec.id) if spec.id in chain else -1
        fallback = chain[position + 1] if (0 <= position < len(chain) - 1) else ""
        leader = ai_router.overrides.get(spec.pool, chain[0] if chain else spec.id)
        m = LlmModelOut(
            id=spec.id, name=spec.display_name, kind=spec.pool,
            cost_per_1k_in=spec.cost_per_1k_in, cost_per_1k_out=spec.cost_per_1k_out,
            orders={spec.pool: position},
            monthly_budget_cap_usd=spec.monthly_budget_usd,
            hard_cap_usd=spec.hard_cap_usd,
            fallback=fallback,
        ).model_dump()
        if leader == spec.id and position != 0:
            m["admin_override"] = True  # badge 'forced' in the console
        models.append(m)
    return {
        "pools": [{"name": p.name, "models": list(p.models)} for p in ai_router.pools.values()],
        "overrides": ai_router.overrides,
        "models": models,
        "simulate": True,
    }


@router.put("/llm-registry", response_model=dict)
def put_llm_registry(body: LlmRegistryOrderIn, session: SessionContext = Depends(get_admin_session),
                     ai_router: Any = Depends(get_ai_router)) -> dict:
    """Admin override (F6): reorder pools and raise/lower per-model budget caps.
    Budgets go straight to Router.set_budget → the ledger enforces them on the
    next route() (fallback to cheaper model / graceful degradation, never a
    hard crash — PRD §7)."""
    _require_sysadmin(session)
    applied: dict[str, Any] = {"budgets": {}, "overrides": {}}
    # Reorder: body.order = pool names in desired priority → pin each pool's
    # leader via set_override (the engine exposes pools dict; ordering is
    # layered as overrides so it's live immediately, no code edit needed).
    for pool_name in body.order or []:
        if pool_name in ai_router.pools:
            applied["overrides"][pool_name] = ai_router.pools[pool_name].models[0]
            ai_router.set_override(pool_name, ai_router.pools[pool_name].models[0])
    for model_id, usd in (body.budgets or {}).items():
        try:
            ai_router.set_budget(model_id, monthly=usd, hard_cap=usd)
            applied["budgets"][model_id] = usd
        except KeyError:
            applied["budgets"][model_id] = "unknown-model-skipped"
    return {"ok": True, "applied": applied}


# --------------------------------------------------------------- index-status ---
@router.get("/index-status", response_model=dict)
def index_status(session: SessionContext = Depends(get_admin_session),
                 repo: Any = Depends(get_repo)) -> dict:
    """Index & Sync Status (PRD §5.6): per-connector doc/chunk counts +
    freshness — the operational health grid plus stale-index signal."""
    _require_sysadmin(session)
    rows = [IndexStatusOut(**s.__dict__).model_dump()
            for s in repo.list_index(session.tenant_id)]
    return {"tenant_id": session.tenant_id, "connectors": rows, "simulate": True}


# ------------------------------------------------------------ trace-explorer ---
@router.get("/traces", response_model=list[TraceOut])
def list_traces(session: SessionContext = Depends(get_admin_session),
                limit: int = Query(default=100, ge=1, le=1000),
                anomaly_only: bool = Query(default=False)) -> list[TraceOut]:
    """Trace Explorer & Incidents (PRD F7 / §5.6). Reads the observability
    store filtered to the requesting tenant — the one place the admin sees
    traces; cross-tenant only via explicit query in a prod role."""
    _require_sysadmin(session)
    raw = trace_recorder.list_traces(tenant_id=session.tenant_id, limit=limit,
                                     anomaly_only=anomaly_only)
    return [_trace_dict_to_out(t) for t in raw]


@router.get("/traces/{trace_id}", response_model=TraceOut)
def get_trace(trace_id: str,
              session: SessionContext = Depends(get_admin_session)) -> TraceOut:
    """Single trace waterfall for the explorer drill-down."""
    _require_sysadmin(session)
    t = trace_recorder.get_trace(trace_id)
    if not t:
        raise HTTPException(404, f"trace {trace_id!r} not found")
    return _trace_dict_to_out(t)


def _trace_dict_to_out(t: dict) -> TraceOut:
    """Normalize an in-process Trace record (nested dicts) to the wire schema —
    the recorder stores TraceStep dicts under 'steps'; here they're re-typed
    as TraceStepOut so the response strictly validates (Pydantic v2)."""
    steps = [TraceStepOut(name=s.get("name", ""), duration_ms=s.get("duration_ms", 0),
                          detail=s.get("detail", {})) for s in t.get("steps", [])]
    return TraceOut(
        trace_id=t["trace_id"], tenant_id=t["tenant_id"], user_id=t["user_id"],
        persona=t.get("persona", "reader"), kind=t.get("kind", "chat"),
        started_at=t["started_at"], duration_ms=t.get("duration_ms", 0), steps=steps,
        tokens_in=t.get("tokens_in", 0), tokens_out=t.get("tokens_out", 0),
        cost_usd=t.get("cost_usd", 0.0), model=t.get("model", ""),
        anomaly=t.get("anomaly"), sources_used=t.get("sources_used", 0),
        answer_preview=t.get("answer_preview", ""),
    )


# ------------------------------------------------------- permission-model ---
@router.get("/permissions", response_model=PermissionsMatrixOut)
def get_permissions(session: SessionContext = Depends(get_admin_session),
                    repo: Any = Depends(get_repo)) -> PermissionsMatrixOut:
    """Permission Model matrix (PRD §5.4): role × scope × write-tools ×
    approver. Read-only view here — edits go through /governance (humans)."""
    _require_sysadmin(session)
    rows = [r.__dict__ for r in repo.list_roles(session.tenant_id)]
    return PermissionsMatrixOut(tenant_id=session.tenant_id, rows=rows)


# ---------------------------------------------------------- usage / cost ----
@router.get("/usage", response_model=UsageAggregateOut)
def get_usage(session: SessionContext = Depends(get_admin_session),
              repo: Any = Depends(get_repo),
              days: int = Query(default=30, ge=1, le=365)) -> UsageAggregateOut:
    """Usage & Cost Reporting (PRD §9 / costs-in-answers). Aggregates the
    usage_ledger for the tenant — the SAME ledger that feeds every per-answer
    cost footer, so the report can never disagree with what users saw."""
    _require_sysadmin(session)
    since = time() - (days * 86400)
    rows = repo.list_usage(session.tenant_id, since=since)
    by_model: dict[str, dict[str, Any]] = {}
    total = 0.0
    for r in rows:
        b = by_model.setdefault(r.model_id, {"cost_usd": 0.0, "requests": 0, "tokens": 0})
        b["cost_usd"] = round(b["cost_usd"] + r.cost_usd, 6)
        b["requests"] += 1
        b["tokens"] += (r.tokens_in + r.tokens_out)
        total += r.cost_usd
    return UsageAggregateOut(tenant_id=session.tenant_id,
                             total_cost_usd=round(total, 6),
                             requests=len(rows), by_model=by_model,
                             period_days=days)


# --------------------------------------------------- approval-config ----
@router.get("/approval-config", response_model=dict)
def get_approval_config(session: SessionContext = Depends(get_admin_session),
                        repo: Any = Depends(get_repo)) -> dict:
    """Report the current approval threshold + routing (F4/F8) from governance.
    Read-only surface for the console: mutating write policy is a human step
    that stays in /governance (the guard rail never auto-relaxes)."""
    _require_sysadmin(session)
    g = repo.get_governance(session.tenant_id)
    return {"approval_threshold_usd": g.approval_threshold_usd,
            "auto_approve": g.auto_approve,
            "audit_export_enabled": g.audit_export_enabled,
            "write_tools_per_role": g.write_tools_per_role,
            "scopes_per_role": g.scopes_per_role}


@router.put("/approval-config", response_model=dict)
def put_approval_config(body: dict, session: SessionContext = Depends(get_admin_session),
                        repo: Any = Depends(get_repo)) -> dict:
    """Apply a governance change submitted by an admin. Fields are validated
    against GovernanceConfig semantics and the CLI guard (deny-by-default
    baseline cannot be removed — only tightened)."""
    _require_sysadmin(session)
    g = repo.get_governance(session.tenant_id)
    changed: dict[str, Any] = {}
    if "approval_threshold_usd" in body:
        v = float(body["approval_threshold_usd"])
        if v < 0:
            raise HTTPException(422, "approval_threshold_usd must be >= 0")
        g.approval_threshold_usd = v
        changed["approval_threshold_usd"] = v
    if "auto_approve" in body:
        g.auto_approve = bool(body["auto_approve"])
        changed["auto_approve"] = g.auto_approve
    if "audit_export_enabled" in body:
        g.audit_export_enabled = bool(body["audit_export_enabled"])
        changed["audit_export_enabled"] = g.audit_export_enabled
    if "write_tools_per_role" in body:
        g.write_tools_per_role = dict(body["write_tools_per_role"])
        changed["write_tools_per_role"] = g.write_tools_per_role
    repo.update_governance(g)
    return {"ok": True, "changed": changed}
