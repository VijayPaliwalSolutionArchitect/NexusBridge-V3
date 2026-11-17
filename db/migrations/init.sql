-- =============================================================================
-- NexusBridge V2 — init.sql (Postgres + pgvector)
-- Owner: SHIVAM ITCS · Doctrine: migrations are the ONLY way schema changes
-- enter the system (PRD §7 NFR: pinned, reviewable, idempotent). Every table
-- carries tenant_id as a leading partition key — hard tenant isolation is a
-- data-plane property, not an app-layer hope (PRD §7). Applied automatically
-- on first container boot via docker-entrypoint-initdb.d; apply.sql re-runs
-- it idempotently against an existing database (CREATE ... IF NOT EXISTS +
-- checks, so re-running never fails and never duplicates).
-- =============================================================================

-- pgvector extension for bge-m3 embeddings (hybrid retrieval F3).
-- CREATE EXTENSION is idempotent by default.
CREATE EXTENSION IF NOT EXISTS vector;

-- ---------------------------------------------------------------------------
-- tenants — the partition root. Every other table is scoped by tenant_id.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tenants (
    id                TEXT PRIMARY KEY,          -- stable slug, e.g. 't_acme'
    name              TEXT NOT NULL,
    domain            TEXT NOT NULL UNIQUE,
    ms_entra_tenant_id TEXT NOT NULL DEFAULT '', -- Entra tenant GUID (F1 SSO)
    plan              TEXT NOT NULL DEFAULT 'pro',
    status            TEXT NOT NULL DEFAULT 'active',
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- app_registrations — Entra app + delegated scopes per tenant (F1).
-- NOTE: client SECRETS never live here (PRD §7 secret vaulting) — this table
-- holds only the public identity metadata the console needs to render.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS app_registrations (
    id              TEXT PRIMARY KEY,
    tenant_id       TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    app_name        TEXT NOT NULL,
    client_id       TEXT NOT NULL,               -- application (client) ID
    allowed_scopes  TEXT NOT NULL DEFAULT '',    -- comma-separated OIDC scopes
    enabled         BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- one active registration per app per tenant
    UNIQUE (tenant_id, app_name)
);

-- ---------------------------------------------------------------------------
-- connectors — Graph/Dataverse wire-ups + scope registry (PRD §5.4).
-- scopes is a comma-separated ACL footprint (e.g. 'sales,support').
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS connectors (
    id            TEXT NOT NULL,
    tenant_id     TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    source        TEXT NOT NULL,                -- 'sharepoint' | 'onedrive' | 'dataverse'
    driver        TEXT NOT NULL DEFAULT 'graph',-- graph_connector | dataverse_connector
    scopes        TEXT NOT NULL DEFAULT '',
    enabled       BOOLEAN NOT NULL DEFAULT TRUE,
    last_sync_at  TIMESTAMPTZ,
    status        TEXT NOT NULL DEFAULT 'idle', -- idle|syncing|error|stale
    error         TEXT,
    PRIMARY KEY (tenant_id, id)
);

-- ---------------------------------------------------------------------------
-- index_status — per-connector doc/chunk counts + freshness (F3 index sync).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS index_status (
    tenant_id      TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    connector_id   TEXT NOT NULL,
    docs_count     INTEGER NOT NULL DEFAULT 0,
    chunks_count   INTEGER NOT NULL DEFAULT 0,
    last_indexed_at TIMESTAMPTZ,
    stale          BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (tenant_id, connector_id)
);

-- ---------------------------------------------------------------------------
-- usage_ledger — one row per LLM request; feeds Usage & Cost reports AND the
-- per-answer cost footer (PRD §9 / F7). Append-only; never updated in place.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS usage_ledger (
    id          BIGSERIAL PRIMARY KEY,
    tenant_id   TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    user_id     TEXT NOT NULL DEFAULT 'system',
    model_id    TEXT NOT NULL,
    cost_usd    NUMERIC(14,6) NOT NULL DEFAULT 0,
    tokens_in   INTEGER NOT NULL DEFAULT 0,
    tokens_out  INTEGER NOT NULL DEFAULT 0,
    at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    trace_id    TEXT
);
CREATE INDEX IF NOT EXISTS idx_usage_tenant_at ON usage_ledger (tenant_id, at DESC);

-- ---------------------------------------------------------------------------
-- audit_log — append-only, immutable by convention (PRD F8): no UPDATE/DELETE
-- grants for app roles. Every Dataverse write and every approval decision
-- appends a row via audit_sink.py.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS audit_log (
    id          BIGSERIAL PRIMARY KEY,
    tenant_id   TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    actor       TEXT NOT NULL,                  -- user_id (or 'system')
    action      TEXT NOT NULL,                  -- e.g. 'dataverse.write.approve'
    target      TEXT NOT NULL DEFAULT '',       -- table:record
    diff_json   TEXT NOT NULL DEFAULT '{}',     -- before/after (audit_sink payload)
    at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_audit_tenant_at ON audit_log (tenant_id, at DESC);

-- ---------------------------------------------------------------------------
-- approvals — human-in-the-loop write requests (F4/F8). Lifecycle:
-- pending → approved | denied. Deny = zero mutation (approvals.py enforces).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS approvals (
    id              TEXT PRIMARY KEY,
    tenant_id       TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    requester_id    TEXT NOT NULL,
    requester_persona TEXT NOT NULL,
    tool            TEXT NOT NULL,              -- e.g. 'upsert_opportunity'
    table_name      TEXT NOT NULL,              -- Dataverse logical name
    record_id       TEXT NOT NULL DEFAULT '',
    fields_before   TEXT NOT NULL DEFAULT '{}', -- pre-image JSON (diff view)
    fields_after    TEXT NOT NULL DEFAULT '{}', -- proposed post-image JSON
    reason          TEXT NOT NULL DEFAULT '',
    status          TEXT NOT NULL DEFAULT 'pending', -- pending|approved|denied
    approver_id     TEXT,
    decision_note   TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_at      TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_approvals_tenant_status
    ON approvals (tenant_id, status, created_at DESC);

-- ---------------------------------------------------------------------------
-- saved_queries — user saved prompts + scheduled digests (F8).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS saved_queries (
    id          TEXT NOT NULL,
    tenant_id   TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    user_id     TEXT NOT NULL,
    label       TEXT NOT NULL,
    query       TEXT NOT NULL,
    persona     TEXT NOT NULL DEFAULT 'reader',
    schedule    TEXT NOT NULL DEFAULT '',       -- '' manual; cron expr for digests
    enabled     BOOLEAN NOT NULL DEFAULT TRUE,
    last_run_at TIMESTAMPTZ,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, id)
);

-- ---------------------------------------------------------------------------
-- role_matrix — role × scope × write-tools × approver (PRD §5.4). Mirrors the
-- deny-by-default guard rail in services/mcp/guard_rail.py; the guard rail is
-- the enforcement point, this table is the source it loads from.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS role_matrix (
    tenant_id    TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    role         TEXT NOT NULL,
    scopes       TEXT NOT NULL DEFAULT '',      -- comma-separated ACL scopes
    write_tools  TEXT NOT NULL DEFAULT '',      -- comma-separated tool names
    approver     BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, role)
);

-- ---------------------------------------------------------------------------
-- governance — one row per tenant: thresholds + per-role policy (F6/F8).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS governance (
    tenant_id              TEXT PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
    write_tools_per_role   TEXT NOT NULL DEFAULT '{}',  -- JSON map
    scopes_per_role        TEXT NOT NULL DEFAULT '{}',  -- JSON map
    approval_threshold_usd NUMERIC(14,2) NOT NULL DEFAULT 1000.00,
    auto_approve           BOOLEAN NOT NULL DEFAULT FALSE,
    audit_export_enabled   BOOLEAN NOT NULL DEFAULT TRUE
);
