"""
config.py — Pydantic Settings for the NexusBridge V2 API.
Owner: SHIVAM ITCS · Doctrine: config is environment, never code — a single
.env (see .env.example) drives the whole stack; SIMULATE=1 drops every
external service for a fully local demo. Secrets NEVER land in code or dumps:
Entra/D365 client secrets, provider keys, DB passwords all come from env and
— in prod — are injected by the VPS deploy's secret vault (deploy/README, PRD §7).

Pydantic v2 pattern: Settings is the single source of truth; each service
reads its slice via `from app.config import settings` (the module-level
singleton). SubApps never construct their own settings object — that would
let env drift between layers.
"""
from __future__ import annotations

import os
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All environment-driven knobs. Defaults are chosen so `uvicorn` boots
    with zero configuration (SIMULATE=1) and the API returns seeded demo data.

    Naming convention: <AREA>_<KEY>, e.g. MS_* for Microsoft/Entra, DV_* for
    Dataverse, LLM_* for model routing, N8N_* for the approval workflow.
    """

    model_config = SettingsConfigDict(
        env_file=os.getenv("ENV_FILE", ".env"),  # allow an explicit path override
        env_file_encoding="utf-8",
        extra="ignore",                          # future vars must not break boot
        case_sensitive=False,
    )

    # ---- app ---------------------------------------------------------------
    app_name: str = "NexusBridge V2 API"
    debug: bool = Field(default=True)
    api_version: str = "v1"
    simulate: bool = Field(default=True, description="SIMULATE=1 → mocks everywhere, zero external services")

    # ---- CORS (web + admin apps sit on a different origin; reverse proxy may
    #      unify them, in which case this is just a safety net) --------------
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000", "http://localhost:3001"])

    # ---- database ----------------------------------------------------------
    # SIMULATE uses in-memory stores; DATABASE_URL only consulted when SIMULATE=0.
    database_url: str = Field(default="", description="postgresql+psycopg://... — prod only")

    # ---- cache / vector / observability (PRD §6.1b, §6.1c) ------------------
    redis_url: str = "redis://localhost:6379/0"
    qdrant_url: str = "http://localhost:6333"
    vector_backend: str = Field(default="pgvector", description="pgvector | qdrant (one interface, services/common/vectorstore.py)")
    observability_backend: str = Field(default="none", description="none | langfuse | langsmith")

    # ---- Microsoft Entra / M365 (SSO F1) ------------------------------------
    ms_entra_tenant_id: str = ""
    ms_client_id: str = ""
    ms_client_secret: str = ""            # secret — prod injects from vault
    ms_authority: str = "https://login.microsoftonline.com/common"
    ms_redirect_uri: str = "http://localhost:8000/api/v1/auth/callback"
    ms_graph_scope: str = "https://graph.microsoft.com/.default"

    # ---- Dataverse ----------------------------------------------------------
    dv_environment_url: str = ""
    dv_client_id: str = ""
    dv_client_secret: str = ""            # secret — app-role auth, no user creds
    dv_scope: str = "https://org.api.crm.dynamics.com/.default"

    # ---- LLM / routing (F6) --------------------------------------------------
    llm_registry_json: str = Field(default="", description="optional path to a registry override JSON")
    ai_router_mode: str = Field(default="sim", description="sim → SimLLM pool; real → provides via engine.py")

    # ---- approval workflow (F8) ----------------------------------------------
    n8n_webhook_url: str = Field(default="", description="POST approval intents to this n8n workflow when set")

    # ---- audit sink (F4/F7) ---------------------------------------------------
    audit_sink_path: str = Field(default="", description="JSONL file sink; empty → in-memory (SIMULATE)")

    # ---- embedding / reranker (SIMULATE-able) --------------------------------
    embed_backend: str = Field(default="sim", description="sim | bge-m3")
    rerank_backend: str = Field(default="sim", description="sim | bge-reranker-v2-m3")

    # ---- demo seeding --------------------------------------------------------
    seed_demo: bool = Field(default=True, description="seed connectors/tenants/queries when store is empty")

    # ---- security NFR ---------------------------------------------------------
    # trusted proxy count for X-Forwarded-For (nginx/Caddy sit in front, PRD §7)
    ip_trusted_proxy_count: int = 1
    request_size_limit_bytes: int = 2 * 1024 * 1024


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Cache the singleton so every layer reads one immutable settings image."""
    return Settings()


# module-level singleton — import: `from app.config import settings`
settings = get_settings()
