# NexusBridge V2 — M365 & D365 AI Copilot Workspace

**A white-label AI Copilot that answers your team's questions across SharePoint, OneDrive and Dynamics 365 with citations you can trust — and writes to Dataverse only after a human approves. Deployed on your VPS, on your budget caps, in 5 days.**

> Owner: SHIVAM ITCS (Principal: Vijay) · GitHub org: VijayPaliwalSolutionArchitect
> Predecessor: NexusBridge V1 · Sibling: AuroraDesk (shares the `engine.py` router spine)
> Approved for V2 build per `PRDs/NexusBridge-V2-PRD.md` (v2.0, 298 lines).

---

## Elevator Pitch (PRD §13)

> "NexusBridge is a white-label AI Copilot that answers your team's questions across SharePoint, OneDrive and Dynamics 365 with citations you can trust — and writes to Dataverse only after a human approves. Deployed on your VPS, on your budget caps, in 5 days."

**Differentiators we lead with:**

- Answers with **per-answer citations + cost + trace** — trust + governance, the two things clients distrust about "AI".
- **Write-only-with-approval** to D365 — audited, reviewable, compliance-friendly.
- **Hybrid retrieval + rerank** on bge + pgvector/Qdrant — higher precision than naive RAG.
- **Budgeted multi-LLM routing** — clients control spend; no bill shock.
- **5-day onboarding**, self-hosted, HIPAA + DPDP Act 2023 (India) readiness.

---

## What This Repo Is

| Surface | Audience | Entry |
|---|---|---|
| **Client Frontend** (`apps/web`) — Copilot Chat w/ sources rail + cost/trace footer, My Documents, Saved Queries, Approvals Inbox, Governance Settings | Tenant users + dept power-users | `/copilot`, `/my-docs`, `/saved-queries`, `/approvals`, `/governance` |
| **Admin Panel** (`apps/web/admin/*`) — Tenants & App Registrations, Connectors & Scope, LLM Registry, Index & Sync, Trace Explorer, Permission Model, Usage & Cost | SHIVAM operators (Vijay) | `/admin/*` |
| **API spine** (`services/api`) — FastAPI, SSE chat streaming, all CRUD + admin endpoints | all surfaces | `/v1/*`, `/healthz`, `/readyz` |
| **Hybrid retrieval engine** (`services/nexus-bridge`) — OURS core | engine | embed → parallel retrieve → RRF fuse → rerank → cite |
| **Connectors** (`services/connectors`) — MS Graph + Dataverse, ACL-aware, sync state | engine + sync | — |
| **MCP tool server** (`services/mcp`) — fastmcp tools + deny-by-default guard rail + approval intent + audit sink | write path | `update_case`, `upsert_opportunity`, `create_lead` |
| **AI router** (`services/ai-router/engine.py`) — OUR ~600-line budgeted multi-LLM router (replaces LiteLLM; shared with AuroraDesk) | all LLM calls | — |
| **Data spine** (`db/migrations`, `services/common`) — pgvector/Qdrant/Redis, observability one-switch | platform | — |

## Architecture (PRD §6)

```
User query (copilot chat)
   │
   ├──► engine.py: intent parse + query planning
   │                                     Hybrid Retrieval (nexus-bridge)
   │    ┌─────────────┬──────────────────┐
   │    ▼             ▼                  ▼
   ├─► Embed          BM25 keyword       Metadata filter
   │    (bge-m3)      (pg FTS / Qdrant)   (tenant, persona ACL, type, dates)
   │
   ├─► Parallel retrieve:
   │      Graph connector      → SharePoint/OneDrive (Graph SDK, deleg tokens)
   │      Dataverse connector  → records (Web API, app-roles)
   │      Vector store         → pgvector + Qdrant semantic hits
   │
   ├─► Fuse   (Reciprocal Rank Fusion)
   ├─► Rerank (bge-reranker-v2-m3)
   ├─► Cite   (source cards: doc path + excerpt + URL per claim)
   │
   └─► Generator (engine.py-routed model) → grounded answer + cost/trace footer
        ▲
        └── Redis cache: (a) embedding cache (b) query→answer cache (c) rate limit
```

**Write path** (parallel to retrieval): `tool call → MCP server (fastmcp) → guard rail (deny-by-default) → approval intent → n8n → audit log → execute on Dataverse Web API`.

**Observability:** per-request trace → Langfuse (prod) / LangSmith (local) / console (SIMULATE); incident + cost ledger feed the admin panel.

## Build vs Adopt (PRD §9 — verified stars/licenses, sales evidence)

| Component | Decision | Reference | License | OURS glue |
|---|---|---|---|---|
| Microsoft Graph SDK | **Adopt** | ~2k★, huge Maven/PyPI downloads | MIT | connector orchestration, pagination, deleg-token refresh |
| Dataverse Web API SDK | **Adopt** | Microsoft-published | MIT | app-role auth, table metadata mapping |
| bge-m3 embeddings | **Adopt** | BAAI, massive HF downloads | MIT | chunking + MTE(>1k) index strategy |
| bge-multilingual-embedding | **Adopt** | BAAI, HF | MIT | language detection for index routing |
| bge-reranker-v2-m3 | **Adopt** | BAAI, HF | MIT | RRF→rerank ordering, citation boost |
| pgvector | **Adopt** | pgvector org (~18k★) | PostgreSQL license | hybrid fusion over FTS+vector, metadata filter pushdown |
| Qdrant | **Adopt** | ~26k★ | Apache-2.0 | multi-tenancy namedspaces, BM25 sidecar |
| Redis | **Adopt** | redis (~70k★) | BSD-3-Clause | cache, rate-limit, approval state |
| fastmcp | **Adopt** | jlowin (~4k★) | MIT | MCP tool definitions — OURS wrap guard rail + audit |
| n8n | **Adopt** | ~80k★, thriving community | MIT / fair-code (self-host ok) | approval workflows, digest scheduling |
| Langfuse (prod) | **Adopt** | ~15k★ | MIT (self-host) | traces, token/cost ledger, incidents |
| LangSmith (local) | **Adopt** | LangChain | DNI/README freely usable locally | eval harness, experiment tracking |
| **nexus-bridge hybrid retrieval** | **OURS** | — | proprietary | RRF fuse, metric filters, citation model |
| **Graph / Dataverse connectors** | **OURS** | — | proprietary | scope ACL, cache-aware refresh, sync state |
| **MCP tool server** | **OURS** | — | proprietary | guard rail, human-confirmation intent, audit sink |
| **Admin console** | **OURS** | — | proprietary | tenants, LLM registry, trace explorer, reports |

**Doctrine:** adopt everything above; our proprietary moat is the glue. Never rebuild a golden OSS (see `MASTER-REUSE-MAP.md`).

## Quickstart (fully offline — SIMULATE mode)

```bash
# 1. Configure (all defaults are simulation-safe; no real credentials needed)
cp .env.example .env          # SIMULATE=1 is the default story

# 2. API (FastAPI, uv):
make install
make db-init                  # sqlite in SIMULATE / postgres migrations in prod
make dev                      # uvicorn :8000, plus optional: make dev-web (Next.js :3000)

# 3. Chat with the copilot (deterministic sim answers, no external calls):
curl -N http://localhost:8000/v1/copilot/chat \
  -H 'content-type: application/json' \
  -d '{"tenant_id":"tenant-1","user_id":"user-1","persona":"sales","message":"where is the Q3 forecast doc?"}'

# 4. Tests (evals-gate suite):
make test
```

| Command | What it does |
|---|---|
| `make help` | List targets |
| `make install` | pip install pinned `requirements.txt` |
| `make dev` | Run API on :8000 (SIMULATE) |
| `make dev-web` | Run Next.js web app on :3000 |
| `make simulate` | Full local stack (api + web) in sim mode |
| `make test` | pytest evals-gate suite (recall, grounding, write-confirmation, budgets, isolation, API smoke) |
| `make lint` | ruff check (if installed) |
| `make migrate` | Apply idempotent DDL via `db/migrations/apply.py` |
| `make docker-up` | Full compose stack (pgvector + qdrant + redis + api + web + n8n + langfuse) |

## Features delivered (PRD §3, F1–F9)

- **F1** Entra ID SSO — OIDC + PKCE (`services/api/app/sim/simulators.py` dev-mode `/login`+`/callback`, real path in `auth.py` via `msal`); group→persona mapping.
- **F2** Hybrid retrieval — bge-m3 + BM25 + metadata filter → parallel Graph/Dataverse/vector → RRF fuse → bge-reranker-v2-m3 → cite.
- **F3** NL copilot with "no-gift" decline when ungrounded.
- **F4** Dataverse CRUD via MCP tools with before/after snapshot + immutable audit.
- **F5** Cross-source synthesis with per-claim source cards.
- **F6** Multi-LLM routing: 5 pools, per-model monthly budget + hard caps, fallback chain, admin override.
- **F7** Per-request trace + cost in every answer footer; expandable trace view.
- **F8** Write tool calls never execute without approval (or configured auto-approve for allowed roles).
- **F9** n8n approval webhook adapter + expiry + threshold policies (SIMULATE ships an in-process approver).

## NFR highlights (PRD §7)

Tenant isolation is a hard data-plane rule (`tenant_id` on every connector/filter/collection/cache key) · HIPAA + DPDP readiness (audit/consent/purpose logs, residency pinning) · non-root containers (UID 10001) · pinned deps + lockfiles · p95 query < 4 s (cached < 1 s) · graceful degradation to retrieval-only when the LLM is down.

## Docs

- `docs/ARCHITECTURE.md` — pipeline, write path, data spine, security model
- `docs/ONBOARDING-5DAY.md` — PRD §11 runbook (Day 1–5, exits)
- `docs/API.md` — full API reference
- `docs/TESTING.md` — evals-gate suite mapping to PRD §10
- `deploy/README.md` — VPS deploy + 8-step smoke test (PRD §12)
- `docs/SOURCE-BLUEPRINT.txt` — original blueprint (untouched)

---

*NexusBridge V2 — SHIVAM ITCS. All ADOPT components verified against upstream repo/license data; OURS modules remain proprietary and form the competitive moat.*
