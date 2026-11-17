#!/bin/sh
# =============================================================================
# NexusBridge V2 — API entrypoint
# Owner: SHIVAM ITCS · Doctrine: idempotent boot — migrations then serve.
# 1. Apply idempotent DDL (sqlite in SIMULATE, postgres in prod)
# 2. Seed SIMULATE fixtures (no-op in prod if tables non-empty)
# 3. Start uvicorn as non-root (container USER is already 10001)
# =============================================================================
set -eu

echo "[entrypoint] applying idempotent migrations..."
cd /app/api && python -m app.db_apply

echo "[entrypoint] seeding sim data if needed..."
python -m app.seed --if-empty

echo "[entrypoint] starting uvicorn :8000"
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 \
  --workers "${UVICORN_WORKERS:-2}" \
  --no-access-log
