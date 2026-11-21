# NexusBridge V3 Complete System Architecture & Operational Blueprint

> **System Owner:** Vijay Paliwal / SHIVAM ITCS  
> **Platform Version:** NexusBridge V3 Enterprise Dual-Runtime Platform  
> **Status:** Production-Ready & Tested (29/29 Green Unit/Integration Tests)  
> **Target Deployments:** Multi-Tenant Enterprise VPS / Azure Kubernetes / Docker Compose  

---

## 1. Executive Summary

NexusBridge V3 is an enterprise-grade AI Copilot and Ingress platform that unifies high-performance C# (.NET 8 LTS) edge ingress with advanced Python AI, Hybrid RAG, 5-Pool Budget Routing, and Next.js 15 App Router presentation.

Designed as the intelligence bridge between Microsoft 365 (SharePoint, OneDrive, Exchange) and Microsoft Dynamics 365 (Dataverse, CRM, Power Platform), NexusBridge V3 solves enterprise compliance challenges:
1. **Citation Grounding:** Zero hallucination via strict source card attribution across documents and CRM records.
2. **Governed Mutations:** Human-in-the-loop approvals before any write commits to Dataverse or SharePoint.
3. **Multi-LLM Cost Governance:** 5-pool tiered fallback routing with hard monthly spending caps and zero unexpected bills.
4. **Sub-second Telephony Ingress:** .NET 8 edge gateway handling Twilio HMAC-SHA1 validation, 20ms WebSocket media pumps, and Microsoft Graph change notifications.

---

## 2. Five-Band System Architecture

```mermaid
graph TD
    User["Enterprise User / Customer"] -->|Web / Voice / Webhook| IngressEdge

    subgraph "Band 1: Edge & Telephony Ingress (.NET 8 LTS - Port 8085)"
        IngressEdge["NexusGateway (.NET 8 Core)"]
        TwilioSec["Twilio HMAC-SHA1 Validator"]
        DIDRouter["DID -> Persona Router"]
        MediaPump["WebSocket 20ms Media Pump"]
        GraphWH["Microsoft Graph Change Notification Handler"]
        DataverseWH["Dataverse Business Events Webhook"]
        IngressEdge --> TwilioSec
        IngressEdge --> DIDRouter
        IngressEdge --> MediaPump
        IngressEdge --> GraphWH
        IngressEdge --> DataverseWH
    end

    subgraph "Band 2: Voice & Telephony Runtime (Port 8091)"
        VoiceRuntime["Voice Orchestration Core"]
        DeepgramSTT["Streaming STT (Deepgram/Azure)"]
        ElevenTTS["Ultra-low Latency TTS (ElevenLabs/Cartesia)"]
        VoiceRuntime --> DeepgramSTT
        VoiceRuntime --> ElevenTTS
    end

    subgraph "Band 3: Intelligence & Integrations (Python 3.12+ - Ports 8080/8090)"
        NexusBridgeSvc["services/nexus-bridge (Port 8090)"]
        APISvc["services/api (Port 8000)"]
        AIRouter["services/ai_router (5-Pool Budget Router)"]
        MCP["FastMCP Tool Server (deny-by-default)"]
        HybridRAG["Hybrid RAG Engine (bge-m3 + BM25 + RRF k=60)"]
        
        NexusBridgeSvc --> HybridRAG
        NexusBridgeSvc --> MCP
        APISvc --> AIRouter
    end

    subgraph "Band 4: Data & Persistence (Ports 5432, 6333, 6379)"
        PG["PostgreSQL 16 + pgvector"]
        Qdrant["Qdrant Vector DB"]
        Redis["Redis 7 (Session, Rate Limits, Cache)"]
    end

    subgraph "Band 5: Client & Admin Surface (Next.js 15 - Port 3000)"
        Web["Copilot Chat + Workspace UI"]
        Admin["Enterprise Admin Console (/admin)"]
        Approvals["Human-in-the-Loop Visual Diff Approvals"]
    end

    IngressEdge -->|HTTP/REST / WebSocket| VoiceRuntime
    IngressEdge -->|HTTP/REST / Events| NexusBridgeSvc
    VoiceRuntime -->|LLM & RAG queries| APISvc
    Web -->|Next.js Server Actions / REST| APISvc
    Admin -->|Tenant / Registry Config| APISvc
    
    NexusBridgeSvc --> PG
    NexusBridgeSvc --> Qdrant
    APISvc --> PG
    APISvc --> Redis
    IngressEdge --> Redis
    IngressEdge --> PG
```

---

## 3. Network Ports & Protocols Matrix

| Service | Port | Protocol | Framework / Stack | Responsibility |
|---|---|---|---|---|
| `gateway-dotnet` | `8085` | HTTP / WebSocket | .NET 8 ASP.NET Core LTS | Twilio HMAC, WebSocket media stream pump, Graph/Dataverse webhooks |
| `nexus-bridge` | `8090` | HTTP / REST | Python FastAPI | Document chunking, hybrid vectorstore, Graph & Dataverse OData, FastMCP |
| `api` | `8000` | HTTP / SSE / REST | Python FastAPI | Session management, 5-pool AI router, approvals inbox, admin REST APIs |
| `web` | `3000` | HTTP / HTML / RSC | Next.js 15 (React 19) | Copilot Workspace, visual diff approvals, tenant admin console |
| `postgres` | `5432` | PostgreSQL | PostgreSQL 16 + pgvector | Relational schema, tenants, approval states, vector embeddings |
| `qdrant` | `6333` | HTTP / gRPC | Qdrant v1.12.4 | Multi-tenant isolated collection vector search |
| `redis` | `6379` | RESP | Redis 7.4 Alpine | Distributed caching, session tokens, rate limiting |
| `n8n` | `5678` | HTTP | n8n Workflow Automation | D365 lead sync, approval callbacks, scheduled briefings |
| `langfuse` | `3000` | HTTP | Langfuse v2.103.1 | Distributed LLM traces, token metrics, cost auditing |

---

## 4. Ingress & Edge Gateway (.NET 8)

Located at `apps/gateway-dotnet` and `services/gateway-dotnet`:
- **Twilio Signature Validation:** Computes HMAC-SHA1 over sorted parameters with the tenant auth token and validates against `X-Twilio-Signature`.
- **DID-to-Persona Routing:** Queries Redis with PostgreSQL fallback (`DIDs:Normalized -> TenantId/PersonaId`).
- **Media Stream Pump:** Accepts WebSocket connections on `/media-stream`, buffering audio chunks into 20ms frames and relaying to the speech pipeline.
- **Webhook Handlers:**
  - `POST /api/webhooks/graph-notification`: Handles Microsoft Graph lifecycle change notifications (`validationToken` handshake & resource changes).
  - `POST /api/webhooks/dataverse-event`: Receives Microsoft Dataverse business events and routes to the ingestion engine.
  - Probes: `GET /health` and `GET /ready` for Kubernetes / Docker liveness checks.

---

## 5. Hybrid Retrieval & RAG Pipeline (`services/nexus-bridge`)

1. **Ingestion & Chunking:**
   - Paragraph-aware sliding window chunker: 800 characters with 100 character overlap.
   - Text extraction for PDF, DOCX, Markdown, and plain text.
2. **Dense & Sparse Vector Indexing:**
   - Dual backend: `QdrantVectorStore` and `PgVectorStore`.
   - Embeddings: `bge-m3` dense representation + BM25 keyword index.
3. **Reciprocal Rank Fusion (RRF):**
   - Combines dense semantic hits and lexical keyword hits:
     $$RRF\_Score(d) = \sum_{m \in M} \frac{1}{k + rank_m(d)}$$
   - Parameter $k = 60$. Ensures high recall across cross-source corporate queries.
4. **Connectors:**
   - `GraphConnector`: Microsoft Graph OData connector for Outlook Mail, Calendar events, and OneDrive files.
   - `DataverseConnector`: Dynamics 365 Dataverse connector with AI-source provenance markers (`created_by=ai-nexusbridge`).
5. **FastMCP Server:**
   - Exposes tools: `update_crm_lead`, `schedule_graph_appointment`, `search_hybrid_corpus`.
   - Deny-by-default security guardrails: mutations emit approval intents rather than directly mutating databases.

---

## 6. Multi-LLM 5-Pool Budget Router (`services/ai_router`)

| Pool | Primary Target | Fallback Target | Use Case |
|---|---|---|---|
| **Ultra-Fast** | `groq/llama-3.1-8b` | `deepseek-v3` | Conversational voice turns, simple query parsing, slot filling |
| **Balanced** | `claude-3-5-sonnet` | `gpt-4o-mini` | Copilot chat generation, cross-source RAG synthesis, document summarization |
| **High-Reasoning** | `o1` / `o3-mini` | `claude-3-7-sonnet` | Complex multi-leg business logic, audit validation, legal/financial compliance |
| **Economy** | `gemini-1.5-flash` | `mistral-small` | Batch indexing, offline embedding enrichment, periodic digests |
| **Offline** | `ollama/qwen2.5:14b` | `vllm-local` | Air-gapped deployments, sensitive on-premises data processing |

- **Cost Ledger:** Real-time token counting and USD spend accumulation per tenant.
- **Hard Spend Caps:** Soft warning at 80% quota; automatic graceful degradation to Economy pool or offline simulation once cap is reached.

---

## 7. Human-in-the-Loop Write Governance

Mutations to Dataverse (leads, opportunities, cases) or SharePoint documents cannot execute without affirmative human authorization:

```mermaid
sequenceDiagram
    autonumber
    actor User as Copilot User
    participant Web as Web Client (Next.js)
    participant API as API Core (FastAPI)
    participant MCP as FastMCP Tool Server
    participant Approvals as Approval Inbox
    actor Admin as Dept Approver
    participant D365 as Dynamics 365 Dataverse

    User->>Web: "Update Lead Acme Corp status to Qualified"
    Web->>API: POST /v1/copilot/chat
    API->>MCP: Call update_lead(id="lead-101", status="Qualified")
    MCP->>Approvals: Emit ApprovalIntent(action="UPDATE", diff={before, after})
    Approvals-->>API: Status: PENDING_APPROVAL
    API-->>Web: Reply: "Proposed update generated. Awaiting approval."
    Note over Web,Approvals: Visual diff displayed in Approvals Inbox
    Admin->>Approvals: Review Before/After Diff & Click "Approve"
    Approvals->>D365: Commit PATCH /api/data/v9.2/leads(lead-101)
    D365-->>Approvals: 204 No Content
    Approvals-->>Web: Real-time update: Mutation Committed
```

---

## 8. Verification & Test Suite Results

The platform has been rigorously tested using in-process ASGI test transports on Windows 11 / Python 3.14.

**Test Matrix (29 Passed in 1.53s):**
- `tests/test_api_smoke.py`:
  - `test_healthz_and_readyz_never_500` [PASSED]
  - `test_copilot_chat_returns_sources_cost_trace` [PASSED]
  - `test_documents_scoped_and_flagged` [PASSED]
  - `test_saved_query_crud_roundtrip` [PASSED]
  - `test_approvals_inbox_flow` [PASSED]
  - `test_admin_endpoints_deny_default_persona` [PASSED]
- `tests/test_budget_router.py`:
  - `test_fallback_when_preferred_model_over_budget` [PASSED]
  - `test_hard_cap_exhausts_pool_gracefully` [PASSED]
  - `test_admin_override_is_sanctioned_breach` [PASSED]
  - `test_every_answer_carries_cost_and_traceable_spend` [PASSED]
  - `test_set_budget_structural_replace` [PASSED]
  - `test_default_router_sim_mode_never_touches_network` [PASSED]
- `tests/test_citation_grounding.py`:
  - `test_every_claim_is_grounded[q3 revenue forecast]` [PASSED]
  - `test_every_claim_is_grounded[brightline logistics lead status]` [PASSED]
  - `test_every_claim_is_grounded[o365 adoption issues]` [PASSED]
  - `test_grounding_helper_contract` [PASSED]
- `tests/test_retrieval_recall.py`:
  - `test_golden_query_recall[q3 revenue forecast]` [PASSED]
  - `test_golden_query_recall[brightline logistics lead status]` [PASSED]
  - `test_golden_query_recall[o365 adoption issues]` [PASSED]
  - `test_sim_router_is_grounded_and_priced` [PASSED]
  - `test_cross_source_synthesis` [PASSED]
- `tests/test_tenant_isolation.py`:
  - `test_same_query_two_tenants_disjoint_sources` [PASSED]
  - `test_tenant1_cannot_address_tenant2_corpus` [PASSED]
  - `test_tenant2_cannot_address_tenant1_corpus` [PASSED]
  - `test_vector_leg_namespacing_belt_and_braces` [PASSED]
- `tests/test_write_confirmation.py`:
  - `test_no_mutation_before_approval` [PASSED]
  - `test_deny_is_zero_mutation` [PASSED]
  - `test_approve_then_execute_mutates_once` [PASSED]
  - `test_reader_persona_cannot_trigger_write` [PASSED]
