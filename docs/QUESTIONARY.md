# NexusBridge V3 — Comprehensive Architectural Questionary

> **Author:** Vijay Paliwal / SHIVAM ITCS  
> **Platform:** NexusBridge V3 Enterprise Dual-Runtime Platform  
> **Purpose:** Authoritative reference for technical reviews, client demonstrations, and principal architect evaluations.  

---

## Section A: Product & Business Domain

#### Q1. What is NexusBridge V3?
NexusBridge V3 is a white-label enterprise AI Copilot and Ingress platform that unifies high-performance C# (.NET 8 LTS) edge ingress with Python Hybrid RAG, cross-source knowledge synthesis across Microsoft 365 (SharePoint, OneDrive) and Dynamics 365 (Dataverse, CRM), a 5-pool AI budget router, and a Next.js 15 App Router client workspace.

#### Q2. What core enterprise problem does NexusBridge V3 solve?
Enterprises distrust generative AI because of two major risks:
1. **Hallucination:** Ungrounded models make up plausible but incorrect facts about enterprise data.
2. **Uncontrolled Writes:** Giving an LLM direct write access can corrupt critical CRM records, financial forecasts, or client cases.
NexusBridge V3 solves hallucination with **strict citation grounding and refusal ("no-gift")**, and solves write corruption with **human-in-the-loop approvals with before/after visual diffs**.

#### Q3. What is the deployment model?
NexusBridge V3 is designed for **self-hosted single-tenant or multi-tenant deployments** on customer cloud VPS (Hostinger, AWS EC2, Azure VM, Kubernetes) using Docker Compose, adhering to HIPAA and DPDP Act 2023 data residency requirements.

---

## Section B: Dual-Runtime Architecture

#### Q4. Why does NexusBridge V3 use both .NET 8 and Python?
- **.NET 8 at the Edge (Band 1):** Provides near-zero latency, strict socket control, and high-concurrency throughput for Twilio webhook validation, 20ms WebSocket media streaming pumps, and Graph change notifications without the GIL or GC latency spikes.
- **Python in the Intelligence Core (Band 3):** Powers hybrid RAG, vector operations, token chunking, FastMCP tool execution, and the 5-pool AI budget router, taking full advantage of the Python AI ecosystem.

#### Q5. What are the 5 architectural bands?
1. **Band 1 (Edge Ingress):** .NET 8 Minimal API Gateway (port 8085).
2. **Band 2 (Voice Runtime):** Streaming STT & TTS telephony core (port 8091).
3. **Band 3 (Intelligence & Integrations):** FastAPI core (port 8000) & Nexus-Bridge service (port 8090).
4. **Band 4 (Data & Persistence):** PostgreSQL 16 + pgvector, Qdrant, and Redis 7.
5. **Band 5 (Client & Admin Surface):** Next.js 15 App Router (port 3000).

#### Q6. How do the services communicate?
Internal services communicate over private HTTP/REST, WebSockets (for audio media pumps), and direct database connections (PostgreSQL connection pool and Redis connection multiplexer).

---

## Section C: Hybrid Retrieval & RAG

#### Q7. What embedding and reranking models are used?
- **Embeddings:** BAAI `bge-m3` (1024-dimensional dense vectors + sparse lexical weights).
- **Reranker:** BAAI `bge-reranker-v2-m3` cross-encoder for high-precision final candidate scoring.

#### Q8. Why is Reciprocal Rank Fusion (RRF) used instead of linear score combination?
Dense vector similarity scores (e.g. cosine distance $0.0 \dots 1.0$) and sparse keyword scores (BM25 log-odds $0.0 \dots 40.0$) operate on fundamentally different scales and distributions. Normalizing them introduces calibration artifacts. RRF relies strictly on relative rankings ($k=60$), producing robust, scale-invariant fusion.

#### Q9. What happens when a user query has no relevant documents in the corpus?
The system calculates a claim grounding score against retrieved passages. If the score falls below `min_grounding_score` (0.15), the system declines to guess and returns a polite refusal message with zero hallucinated citations.

---

## Section D: Write Governance & Human-in-the-Loop

#### Q10. Can the LLM directly update a Dynamics 365 lead or create an appointment?
**No.** Direct mutation by an LLM is strictly prohibited. When a write tool is invoked, the FastMCP server captures a before/after snapshot of the target entity, stores it as an `ApprovalIntent` in PostgreSQL, and alerts the Approvals Inbox.

#### Q11. How does the human approver review changes?
In the Next.js 15 workspace (`/approvals`), the approver is presented with a color-coded visual diff showing the exact proposed modifications (green additions, red removals). Clicking "Approve" triggers the authoritative backend execution.

#### Q12. What prevents double-commit on rapid clicks?
Idempotency keys and PostgreSQL row-level locks (`SELECT FOR UPDATE WHERE status = 'PENDING'`) ensure the mutation commits to Dynamics 365 exactly once.

---

## Section E: 5-Pool Budget Router

#### Q13. What are the 5 model pools?
1. **Ultra-Fast:** Groq Llama 3.1 8B, DeepSeek V3 (latency < 400ms).
2. **Balanced:** Claude 3.5 Sonnet, GPT-4o Mini (standard Copilot generation).
3. **High-Reasoning:** OpenAI o1/o3-mini, Claude 3.7 Sonnet (multi-hop analysis).
4. **Economy:** Gemini 1.5 Flash, Mistral Small (background tasks, summaries).
5. **Offline:** Ollama Qwen 2.5 14B, vLLM local (air-gapped / simulated).

#### Q14. What happens when a tenant reaches their monthly budget cap?
The router gracefully degrades requests to the Economy pool or local offline model, preventing unexpected cloud API overages while keeping the Copilot functional.

---

## Section F: Multi-Tenancy & Security

#### Q15. How is tenant isolation enforced at the data layer?
- **PostgreSQL:** Every query enforces `tenant_id` filtering with Row-Level Security (RLS).
- **Qdrant:** Each tenant is assigned a dedicated collection (`tenant_{id}_docs`), physically isolating vector spaces.
- **Redis:** All cache and session keys are prefixed with `t:{tenant_id}:`.

#### Q16. How does authentication work?
Production environments use Microsoft Entra ID (OIDC + PKCE) to issue signed JWTs. In local development, Simulate Mode auto-authenticates demo personas (`sales`, `executive`, `manager`, `admin`).

---

## Section G: Verification & Operations

#### Q17. How many tests exist and how fast do they run?
The suite contains **29 unit and integration tests** covering API smoke, budget routing, grounding, retrieval recall, tenant isolation, and write governance. All 29 tests execute in **~1.5 seconds**.

#### Q18. How does the test suite avoid Windows 11 anyio deadlocks?
The `DirectClient` test harness in `tests/conftest.py` executes ASGI requests in-process via monitored worker threads, eliminating AnyIO event loop threadpool deadlocks on Python 3.14.
