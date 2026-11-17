# =============================================================================
# NexusBridge V2 — VPS deployment guide (PRD §12)
# Owner: SHIVAM ITCS (Vijay) · Doctrine: single VPS, Docker Compose, non-root.
#
# Topology (PRD §6.2/§12.1):
#   nginx/Caddy (TLS) ─► web :3000 (Next.js: tenant client + admin console)
#                       ─► api  :8000 (FastAPI: engine, connectors, MCP server)
#                          ─► postgres+pgvector · qdrant · redis
#                          ─► n8n (approval workflows) · langfuse (traces)
# =============================================================================

## 1. Server prep (Ubuntu 22.04 LTS +)

```bash
sudo apt update && sudo apt install -y ca-certificates curl docker.io docker-compose-v2
sudo usermod -aG docker "$USER" && newgrp docker
```

## 2. Ship the repo (no git needed on the box — scp/rsync a build artifact)

```bash
rsync -az --exclude '.git' --exclude 'node_modules' \
  ./NexusBridge-V2/ user@vps:/opt/nexusbridge/
```

## 3. Secrets — never in env dumps (PRD §7: secret vaulting)

```bash
cd /opt/nexusbridge
cp .env.example .env && $EDITOR .env     # SIMULATE=0, real DATABASE_URL, Entra creds
# prod: prefer a vault (e.g. `docker secret` or Bitwarden) exporting vars at boot
```

## 4. Migrations + images

```bash
make migrate          # idempotent DDL (init.sql + postgres)
docker compose build   # non-root staged images (api UID 10001, web UID 10001)
```

**Pin digests before prod** (PRD §12.1: images digest-pinned):

```bash
docker buildx imagetools inspect pgvector/pgvector:pg16   # copy Digest: sha256:...
# then replace the tag with @sha256:... in compose.yaml
```

## 5. Boot + verify

```bash
docker compose up -d
docker compose ps        # all "healthy"
```

## 6. TLS

Point DNS `*.nexusbridge.example` → VPS IP, then `docker compose -f deploy/Caddyfile` (or nginx) — Caddy grabs Let's Encrypt certs automatically.

---

## PRD §12.2 — 8-step post-deploy smoke test (automated)

| # | Check | Command |
|---|---|---|
| 1 | All services up | `curl -sf http://localhost:8000/readyz` → `{"status":"ok","dependencies":[...]}` |
| 2 | OIDC login, session established | `curl -sfL -o /dev/null -w "%{http_code}\n" https://tenanta.nexusbridge.example/login` → 200 |
| 3 | Golden question → sources + trace footer | `curl -sfN -X POST https://…/v1/copilot/chat -H 'content-type: application/json' -d '{"tenant_id":"tenant-1","user_id":"u1","persona":"sales","message":"where is the Q3 forecast doc?"}'` — answer carries `sources[]` + `trace_id` |
| 4 | Latency p95 pre-cache < 4 s | `make smoke` (time_total probe); load-test with `hey -n 200 -c 20` |
| 5 | Write intent Dry-Run → approval, zero mutation | POST `/v1/approvals` with `"dry_run":true` → status `pending`; GET target record → unchanged |
| 6 | Budget cap + cheap fallback | `SIM_MONTHLY_BUDGET_USD=0.001 python -m services.ai_router.engine` → fallback trace |
| 7 | Tenant isolation | `pytest tests/test_tenant_isolation.py` against staging fixtures |
| 8 | Trace appears (Langfuse + admin trace explorer) | GET `/v1/admin/traces?trace_id=<id>` → same trace object Langfuse shows |

Every smoke step maps 1:1 to a PRD §10 evals-gate test — deploy is gated on the same evidence.

## Day-2 ops (PRD §14 mitigations)

- **Index freshness** — watch `/v1/admin/index-status`; failed-source retry + backfill controls in the same page.
- **Cost** — `/v1/admin/usage` per tenant/model; hard caps stop spend, router falls back automatically.
- **Incidents** — `/v1/admin/traces?anomaly=1`; ops webhook → n8n → email.
- **Backups** — nightly `pg_dump` + encrypted off-box copy (restore drill = go-live checkbox).
- **Upstream advisories** — n8n, Qdrant, langfuse are the highest-churn adoptions; watch their release notes.
