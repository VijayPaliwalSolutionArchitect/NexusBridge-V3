# NexusBridge V3 — Enterprise Dual-Runtime AI Platform

**A white-label Enterprise AI Copilot and Ingress Platform unifying high-performance C# (.NET 8 LTS) edge ingress with Python Hybrid RAG, cross-source knowledge synthesis across SharePoint & Dynamics 365, a 5-pool AI budget router, and Next.js 15 App Router.**

> **Owner:** SHIVAM ITCS (Principal: Vijay Paliwal) · GitHub org: `VijayPaliwalSolutionArchitect`  
> **Status:** Fully Rebuilt, Dual-Runtime Enabled, Verified (29/29 Passing Tests)  
> **Architecture Reference:** `docs/help-docs/nexusbridge_v3_complete_system_architecture.md`  

---

## System Overview & 5-Band Architecture

```
Band 1 (Edge Ingress)         : .NET 8 LTS Gateway (:8085) — Twilio HMAC, 20ms Media WS, Graph/Dataverse Webhooks
Band 2 (Voice Runtime)        : Telephony & Audio Streaming Engine (:8091) — Deepgram STT + Cartesia/ElevenLabs TTS
Band 3 (Intelligence & Logic) : Python Core (:8000/:8090) — FastMCP Server, Hybrid RAG (bge-m3 + BM25 + RRF), 5-Pool Router
Band 4 (Data & Persistence)   : PostgreSQL 16 + pgvector (:5432) · Qdrant (:6333) · Redis 7 (:6379)
Band 5 (Client & Admin)       : Next.js 15 App Router (:3000) — Copilot Workspace, Diff Approvals, Admin Console
```

### Key Differentiators:
- **Zero Hallucination with Source Grounding:** Every claim cites click-through source cards linking directly to SharePoint docs or Dataverse entities.
- **Human-in-the-Loop Write Governance:** Record mutations (leads, cases, opportunities) are proposed with visual before/after diffs and require affirmative approval before committing.
- **5-Pool AI Budget Router:** Dynamic fallback across Ultra-Fast, Balanced, High-Reasoning, Economy, and Offline pools with strict spending caps.
- **Sub-20ms Telephony Ingress:** .NET 8 C# gateway validates incoming Twilio webhooks, extracts audio packets, and pumps 20ms audio frames over low-latency WebSockets.

---

## Network & Ports Matrix

| Service | Port | Runtime / Technology | Description |
|---|---|---|---|
| `gateway-dotnet` | `8085` | .NET 8 ASP.NET Core LTS | Twilio HMAC-SHA1 validation, media stream WebSocket pump, Graph webhooks |
| `nexus-bridge` | `8090` | Python 3.12+ / FastAPI | Document ingestion, chunking, hybrid vectorstore, FastMCP server |
| `api` | `8000` | Python 3.12+ / FastAPI | Core API, 5-pool AI router, approvals inbox, session management |
| `web` | `3000` | Next.js 15 (React 19) / Tailwind CSS | Copilot workspace, visual diff approvals, tenant admin console |
| `postgres` | `5432` | PostgreSQL 16 + pgvector | Relational database, multi-tenant state, vector embeddings |
| `qdrant` | `6333` | Qdrant v1.12.4 | Multi-tenant isolated collection vector search |
| `redis` | `6379` | Redis 7.4 Alpine | Rate-limiting, distributed session cache, media stream state |
| `n8n` | `5678` | n8n Workflow Automation | D365 lead sync, approval callbacks, scheduled briefings |
| `langfuse` | `3000` | Langfuse v2.103.1 | Distributed LLM traces, token metrics, cost auditing |

---

## Directory Structure

```
NexusBridge-V3/
├── apps/
│   ├── gateway-dotnet/           # .NET 8 Ingress Gateway (Twilio HMAC, Media WS, Graph webhooks)
│   │   ├── Program.cs
│   │   ├── NexusGateway.csproj
│   │   └── src/                  # Clean Architecture: Domain, Application, Infrastructure
│   └── web/                      # Next.js 15 App Router (Copilot workspace & Admin console)
│       ├── app/
│       │   ├── (workspace)/      # Copilot chat, my-docs, saved-queries, approvals, governance
│       │   ├── admin/            # Tenant management, LLM registry, usage & cost explorer
│       │   └── auth/             # Entra ID SSO & simulate login
│       └── components/           # UI components, visual diff dialogs, branding
├── services/
│   ├── gateway-dotnet/           # Mirrored .NET 8 gateway service
│   ├── nexus-bridge/             # Standalone Python RAG, chunking, vectorstore, FastMCP (port 8090)
│   ├── api/                      # FastAPI core engine (port 8000)
│   ├── ai_router/                # 5-pool multi-LLM budget router
│   ├── connectors/               # Microsoft Graph & Dataverse OData v4 connectors
│   ├── mcp/                      # FastMCP tools & human confirmation intents
│   └── common/                   # Config, models, security helpers
├── n8n/
│   └── workflows/                # Enterprise automation workflows (D365 sync, approvals, daily brief)
├── db/
│   └── migrations/               # PostgreSQL schema DDL with pgvector extensions
├── deploy/                       # Multi-stage Dockerfiles (.NET 8, Python, Next.js) & Caddy proxy
├── docs/
│   └── help-docs/                # Full architecture, onboarding guides, and runbooks
├── tests/                        # 29 Pytest integration & verification tests (100% passing)
└── compose.yaml                  # Unified multi-service Docker Compose specification
```

---

## Quickstart (Local Simulation Mode)

NexusBridge V3 includes a complete zero-credential simulation mode with seeded golden enterprise datasets:

```bash
# 1. Clone repository
git clone https://github.com/VijayPaliwalSolutionArchitect/NexusBridge-V2.git NexusBridge-V3
cd NexusBridge-V3

# 2. Run test verification (all 29 tests pass locally in ~1.5s)
python -m pytest tests -v

# 3. Launch .NET 8 Ingress Gateway (port 8085)
cd apps/gateway-dotnet
dotnet run

# 4. Launch Python API & AI Router (port 8000)
cd ../../services/api
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000

# 5. Launch Next.js 15 Copilot Web UI (port 3000)
cd ../../apps/web
npm install
npm run dev
```

---

## Verification & Test Results

```
============================== test session starts ==============================
collected 29 items

tests/test_api_smoke.py::test_healthz_and_readyz_never_500 PASSED         [  3%]
tests/test_api_smoke.py::test_copilot_chat_returns_sources_cost_trace PASSED [  6%]
tests/test_api_smoke.py::test_documents_scoped_and_flagged PASSED         [ 10%]
tests/test_api_smoke.py::test_saved_query_crud_roundtrip PASSED           [ 13%]
tests/test_api_smoke.py::test_approvals_inbox_flow PASSED                 [ 17%]
tests/test_api_smoke.py::test_admin_endpoints_deny_default_persona PASSED  [ 20%]
tests/test_budget_router.py::test_fallback_when_preferred_model_over_budget PASSED [ 24%]
tests/test_budget_router.py::test_hard_cap_exhausts_pool_gracefully PASSED  [ 27%]
tests/test_budget_router.py::test_admin_override_is_sanctioned_breach PASSED  [ 31%]
tests/test_budget_router.py::test_every_answer_carries_cost_and_traceable_spend PASSED [ 34%]
tests/test_budget_router.py::test_set_budget_structural_replace PASSED    [ 37%]
tests/test_budget_router.py::test_default_router_sim_mode_never_touches_network PASSED [ 41%]
tests/test_citation_grounding.py::test_every_claim_is_grounded[q3 revenue forecast] PASSED [ 44%]
tests/test_citation_grounding.py::test_every_claim_is_grounded[brightline logistics lead status] PASSED [ 48%]
tests/test_citation_grounding.py::test_every_claim_is_grounded[o365 adoption issues] PASSED [ 51%]
tests/test_citation_grounding.py::test_grounding_helper_contract PASSED   [ 55%]
tests/test_retrieval_recall.py::test_golden_query_recall[q3 revenue forecast] PASSED [ 58%]
tests/test_retrieval_recall.py::test_golden_query_recall[brightline logistics lead status] PASSED [ 62%]
tests/test_retrieval_recall.py::test_golden_query_recall[o365 adoption issues] PASSED [ 65%]
tests/test_retrieval_recall.py::test_sim_router_is_grounded_and_priced PASSED [ 68%]
tests/test_retrieval_recall.py::test_cross_source_synthesis PASSED        [ 72%]
tests/test_tenant_isolation.py::test_same_query_two_tenants_disjoint_sources PASSED [ 75%]
tests/test_tenant_isolation.py::test_tenant1_cannot_address_tenant2_corpus PASSED [ 79%]
tests/test_tenant_isolation.py::test_tenant2_cannot_address_tenant1_corpus PASSED [ 82%]
tests/test_tenant_isolation.py::test_vector_leg_namespacing_belt_and_braces PASSED [ 86%]
tests/test_write_confirmation.py::test_no_mutation_before_approval PASSED [ 89%]
tests/test_write_confirmation.py::test_deny_is_zero_mutation PASSED       [ 93%]
tests/test_write_confirmation.py::test_approve_then_execute_mutates_once PASSED [ 96%]
tests/test_write_confirmation.py::test_reader_persona_cannot_trigger_write PASSED [100%]

======================== 29 passed, 1 warning in 1.53s ========================
```

---

## License & Ownership

Proprietary enterprise software developed by **Vijay Paliwal / SHIVAM ITCS**. All rights reserved.

