"""
main.py — the NexusBridge V2 FastAPI application root.
Owner: SHIVAM ITCS · Doctrine: main is a WIRE-ONLY module — it imports the
four surface routers (workspace, approvals, governance, admin) and the health
probes; it holds ZERO business logic. Every decision lives in deps.py (DI
container), repos.py (persistence), schemas.py (validation) or the services/*
packages. SIMULATE=1 (settings.simulate) swaps every external dependency for
an in-process simulator, so `uvicorn app.main:app` runs the full product
locally with no network, no credentials (PRD §10 demo mode).

Layering (enforced by imports, not review): api/app → services/* only. The
routers never import each other, and nothing reaches into FastAPI internals.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

# The four product surfaces — one thin router per surface (see each file's
# header for its doctrine). They are mounted verbatim; main does not decorate.
from app.api import admin, approvals, governance, workspace
from app.auth import get_current_user, sim_router, router as auth_router
from app.config import settings

# Lite dependency probe — deep check in admin.readyz
from app.schemas import HealthOut


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Startup/shutdown hooks.

    WHY startup is deliberately quiet: the DI container (deps.py) constructs
    everything lazily per-request with lru_cache singletons. Pre-warming the
    pipeline here would render the app unable to boot if any single service
    (Redis, Qdrant, embedder) were down — a non-starter for a health-checked
    single-VPS deployment. Prod wiring can hook Sentry/Honeycomb here.
    """
    # In prod: warm the embedder + connect pools ONCE, guarded so a failure
    # still lets /healthz answer (boot must never be hard-coupled to deps).
    yield
    # Shutdown: flush pending usage/audit rows, close pools (sqlalchemy
    # engine dispose, redis close). SIMULATE mode has nothing to flush.


app = FastAPI(
    title="NexusBridge V2 — M365 & D365 AI Copilot Workspace",
    version=settings.api_version,
    description=(
        "Integration + knowledge hub: grounded answers across SharePoint, "
        "OneDrive and Dynamics 365, with per-answer citations, cost and trace, "
        "and human-confirmed writes to Dataverse (PRD §5, features F1–F9)."
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url=None,
)

# CORS: in SIMULATE the Next.js dev server (localhost:3000) calls the API
# (localhost:8000) — a different origin. In prod the web app is served behind
# the same Caddy domain, so this stays narrow. Token-based auth (OIDC) never
# relies on cookies, so a permissive origin list is acceptable here; CSRF is
# not a concern for bearer-token APIs.
if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,          # no cookies → no credentials needed
        allow_methods=["*"],
        allow_headers=["*"],
    )

# --- Routers ---------------------------------------------------------------
# Prefixes (see each module):
#   workspace  → /v1/copilot/chat, /v1/documents, /v1/saved-queries
#   approvals  → /v1/approvals (+ approve/reject)
#   governance → /v1/governance (+ /export-audit)
#   admin      → /v1/admin/* (sysadmin persona only — 403 otherwise)
#
# SSO (F1): the /v1/auth surface (dev login/callback/me/logout) plus, in
# SIMULATE, the mock Entra OIDC provider under /v1/auth/sim. Every product
# surface below is gated by the get_current_user dependency — applied at the
# router level so no router body had to change. In SIMULATE the dependency
# auto-authenticates the demo sysadmin (tenant_admin@shivam.local); in prod it
# verifies the Entra id_token/session (see app/auth.py).
app.include_router(auth_router)
if settings.simulate:
    # Mock Entra OIDC IdP (discovery/jwks/authorize/token) — demo only.
    app.include_router(sim_router())

# __auth_gate applied once to the four product surfaces (see app/auth.py).
__auth_gate = [Depends(get_current_user)]
app.include_router(workspace.router, dependencies=__auth_gate)
app.include_router(approvals.router, dependencies=__auth_gate)
app.include_router(governance.router, dependencies=__auth_gate)
app.include_router(admin.router, dependencies=__auth_gate)


@app.get("/healthz", response_model=HealthOut, include_in_schema=False, tags=["ops"])
def liveness() -> HealthOut:
    """Lite liveness for proxies/orchestrators — answers even if a dependency
    is down so the fleet can distinguish 'process dead' from 'dependency dead'."""
    return HealthOut(
        status="ok",
        version=settings.api_version,
        simulate=settings.simulate,
        services={"api": "up"},
    )


@app.get("/readyz", response_model=HealthOut, include_in_schema=False, tags=["ops"])
def readiness() -> HealthOut:
    """Deep readiness: exercises the persistence layer through the DI container
    so a wedged store fails the probe instead of queueing 5xx-bound traffic."""
    from app.deps import get_repo

    try:
        get_repo().list()
        return HealthOut(
            status="ok",
            version=settings.api_version,
            simulate=settings.simulate,
            services={"api": "up", "repo": "ready"},
        )
    except Exception as exc:  # noqa: BLE001 — probe surface must never 500
        return HealthOut(
            status="degraded",
            version=settings.api_version,
            simulate=settings.simulate,
            services={"api": "up", "repo": f"error: {exc}"},
        )


# NOTE: the write path (F4/F8) is intentionally NOT mounted here as a router —
# it lives in approvals.py with its own deny-by-default + human-confirmation
# choreography, and MCP tools (services/mcp) are callable only through the
# approved approval service surface. main.py cannot widen that path.
