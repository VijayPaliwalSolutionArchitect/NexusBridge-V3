# NexusBridge V3 — System Architecture

> **Author:** Vijay Paliwal / SHIVAM ITCS  
> **Platform:** NexusBridge V3 Enterprise Dual-Runtime Platform  
> **Repository:** `https://github.com/VijayPaliwalSolutionArchitect/NexusBridge-V2.git`  

---

## 1. Architectural Philosophy

NexusBridge V3 is built on a **dual-runtime doctrine**:
- **C# (.NET 8 LTS) at the Edge:** Used for high-concurrency, low-latency ingress tasks where performance, socket control, and deterministic memory management are critical: Twilio webhook HMAC validation, 20ms WebSocket media stream framing, Microsoft Graph subscription handshakes, and Dataverse business event webhooks.
- **Python 3.12+ in the Core:** Used for language intelligence, AI orchestration, hybrid retrieval, vector operations, and dynamic model routing where the open-source AI ecosystem (FastAPI, FastMCP, PyTorch/ONNX, bge embeddings) is unmatched.
- **Next.js 15 at the Surface:** Serving both the tenant Copilot workspace and the SHIVAM enterprise admin console from a single modern React 19 artifact.

---

## 2. Five-Band Topology

```
+---------------------------------------------------------------------------------------+
| BAND 1: EDGE & TELEPHONY INGRESS (.NET 8 LTS — Port 8085)                             |
| - Twilio HMAC-SHA1 signature verification                                             |
| - DID-to-persona tenant routing via Redis (with Postgres fallback)                    |
| - 20ms media stream WebSocket frame pump (/media-stream)                              |
| - Webhooks: Microsoft Graph lifecycle notifications & Dataverse business events       |
+---------------------------------------------------------------------------------------+
                                           |
                                           v
+---------------------------------------------------------------------------------------+
| BAND 2: VOICE & TELEPHONY RUNTIME (Port 8091)                                         |
| - Streaming Speech-to-Text (STT) via Deepgram Nova-2 / Azure Speech                   |
| - Ultra-low latency Text-to-Speech (TTS) via ElevenLabs / Cartesia / Kokoro           |
| - VAD turn detection and barge-in interrupt handling                                  |
+---------------------------------------------------------------------------------------+
                                           |
                                           v
+---------------------------------------------------------------------------------------+
| BAND 3: INTELLIGENCE & INTEGRATIONS (Python 3.12+ — Ports 8000 / 8090)                 |
| - NexusBridge Core (Port 8090): Ingestion, 800-char chunker, pgvector + Qdrant store  |
| - Hybrid RAG Engine: bge-m3 dense + BM25 sparse + Reciprocal Rank Fusion (k=60)       |
| - 5-Pool Budget Router: Ultra-Fast, Balanced, High-Reasoning, Economy, Offline        |
| - FastMCP Tool Server: deny-by-default execution & approval intent generator          |
+---------------------------------------------------------------------------------------+
                                           |
                                           v
+---------------------------------------------------------------------------------------+
| BAND 4: DATA & PERSISTENCE (Ports 5432, 6333, 6379)                                   |
| - PostgreSQL 16 + pgvector: Relational schema, tenants, approvals, audit logs         |
| - Qdrant v1.12.4: Tenant-isolated semantic collection indices                         |
| - Redis 7.4 Alpine: Caching, session tokens, rate limiting, media frame states        |
+---------------------------------------------------------------------------------------+
                                           |
                                           v
+---------------------------------------------------------------------------------------+
| BAND 5: CLIENT & ADMIN SURFACE (Next.js 15 — Port 3000)                               |
| - Tenant Copilot Workspace: Chat with inline source cards, cost/trace footer          |
| - Approvals Inbox: Visual before/after diff review for human-in-the-loop writes       |
| - Admin Console: Tenant management, LLM registry config, spend telemetry              |
+---------------------------------------------------------------------------------------+
```

---

## 3. Data Flow Pipelines

### 3.1 The Retrieval Path (Read Path)
1. **User Query:** User enters a natural language query in Copilot chat (`/v1/copilot/chat`).
2. **Intent Parsing & Planning:** `query_planner.py` extracts intent, date scopes, tenant scope, and department filters.
3. **Parallel Retrieval:**
   - **Dense Semantic Leg:** `bge-m3` embedding query against Qdrant/pgvector collection.
   - **Sparse Lexical Leg:** BM25 keyword search across title and content tokens.
   - **Connector Leg:** Live SharePoint / OneDrive documents via Microsoft Graph SDK.
   - **Dataverse Leg:** Live CRM leads, accounts, and opportunities via Dataverse Web API.
4. **Reciprocal Rank Fusion (RRF):** Fuses rankings using $RRF(d) = \sum \frac{1}{60 + r(d)}$.
5. **Cross-Encoder Rerank:** Top candidates scored with `bge-reranker-v2-m3`.
6. **Grounding Verification:** Verifies claim overlap with source passages. If score < threshold, triggers safe refusal ("no-gift").
7. **Synthesis & Citation:** Generates answer with click-through source cards citing document path, author, and excerpt.

### 3.2 The Mutation Path (Write Path)
1. **Mutation Trigger:** User asks Copilot to modify CRM or SharePoint data (e.g., "Update lead status to Qualified").
2. **Tool Routing:** FastAPI routes call to `services/mcp/app.py` FastMCP tool server.
3. **Guardrail Interception:** Deny-by-default policy detects state change intent.
4. **Diff Generation:** Generates a structured before/after diff snapshot of the target entity.
5. **Approval Intent Generation:** Emits `ApprovalIntent(status="PENDING_APPROVAL")` and notifies Approvals Inbox.
6. **Human Review:** Department manager reviews visual before/after diff in `/approvals`.
7. **Execution on Approval:** On click "Approve", the server commits the PATCH mutation to Dynamics 365 Dataverse with provenance header `created_by=ai-nexusbridge`.

---

## 4. Multi-Tenant Security & Isolation Doctrine

Tenant isolation is enforced across every layer of the stack:
- **Database Layer:** All tables include `tenant_id NOT NULL` with PostgreSQL Row-Level Security (RLS) policies.
- **Vector Index Layer:** Each tenant operates in an isolated Qdrant collection named `tenant_{tenant_id}_docs`. Cross-tenant queries are structurally prevented.
- **Cache Layer:** All Redis keys are prefixed with `t:{tenant_id}:`.
- **API Layer:** Entra ID JWT validation extracts `tid` and validates that requested resources belong strictly to the caller's tenant.
