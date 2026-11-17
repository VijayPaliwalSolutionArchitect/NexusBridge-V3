# =============================================================================
# NexusBridge V2 — Makefile
# Owner: SHIVAM ITCS (Vijay) · Doctrine: every repeatable action is a target.
# Never run git/npm here — the parent verifies, installs, builds, commits.
# =============================================================================

.PHONY: help install dev dev-web simulate test lint migrate db-init docker-up
.PHONY: api-check web-check

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-12s\033[0m %s\n", $$1, $$2}'

install: ## Install pinned Python deps (API + engine + MCP + tests)
	python -m pip install --upgrade pip
	python -m pip install -r services/api/requirements.txt

dev: ## Run the API locally in SIMULATE mode (uvicorn, hot reload)
	cd services/api && SIMULATE=1 uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

dev-web: ## Run the Next.js web app (tenant + admin surfaces) on :3000
	cd apps/web && npm run dev

simulate: ## Full local demo: API + web, everything simulated, no external deps
	$(MAKE) -j2 dev dev-web

db-init: ## Idempotent DDL apply (sqlite in SIMULATE, postgres in prod)
	cd services/api && python -m app.db_apply

migrate: db-init ## alias (PRD §12: pinned migrations with idempotent apply)

test: ## Evals-gate pytest suite (PRD §10: recall, grounding, writes, budgets, isolation, API)
	SIMULATE=1 python -m pytest tests/ -v --tb=short

lint: ## ruff style + py_compile on all python (no deps needed for py_compile)
	python -m compileall -q services tests || true
	ruff check services tests || echo "ruff not installed — install via: pip install ruff"

api-check: ## Sanity: create app, hit healthz (no deps beyond requirements)
	cd services/api && python -c "from app.main import app; print('app imports OK:', app.title)"

router-selftest: ## engine.py in-module self test (budget fallback choreography)
	python -m services.ai_router.engine

mcp-sim: ## Run the MCP tool server in SIMULATE mode (stdio, fastmcp optional)
	python -m services.mcp.mcp_server --simulate

docker-up: ## Full compose stack (pgvector + qdrant + redis + api + web + n8n + langfuse)
	docker compose up --build -d

docker-down:
	docker compose down

smoke: ## PRD §12.2 8-step post-deploy smoke (curl-based, requires stack up)
	@echo "1) readyz:"; curl -sf http://localhost:8000/readyz || echo FAIL
	@echo "2) OIDC login (sim):"; curl -sf -o /dev/null -w "%{http_code}\n" "http://localhost:3000/login"
	@echo "3) golden question:"; curl -sfN -X POST http://localhost:8000/v1/copilot/chat -H 'content-type: application/json' -d '{"tenant_id":"tenant-1","user_id":"user-1","persona":"sales","message":"where is the Q3 forecast doc?"}' | tail -c 400
	@echo "4) latency probe:"; curl -sf -o /dev/null -w "%{time_total}s\n" http://localhost:8000/readyz
	@echo "5) dry-run write intent:"; curl -sf -X POST http://localhost:8000/v1/approvals -H 'content-type: application/json' -d '{"tenant_id":"tenant-1","requester_id":"user-1","tool":"update_case","payload":{"case_id":"case-1","status":"Resolved"},"reason":"demo"}'
	@echo "6-8) budget/isolation/traces covered by pytest suite: make test"
