# NexusBridge V3 — Component Architecture

> **Owner:** Vijay Paliwal / SHIVAM ITCS  
> **Architecture Level:** Component-Wise Breakdown & Subsystem Specification  

---

## 1. Ingress & Edge Gateway Subsystem (`apps/gateway-dotnet`)

The .NET 8 gateway is designed around ASP.NET Core Minimal APIs for maximum throughput and near-zero memory footprint.

### Key Components:
- **`TwilioSignatureValidator`:**
  - Implements RFC-compliant HMAC-SHA1 signature verification.
  - Reconstructs sorted parameter key-value strings concatenated with the request URL.
  - Compares computed hash against `X-Twilio-Signature` using constant-time comparison to eliminate timing attacks.
- **`TenantRoutingResolver`:**
  - Extracts the destination DID (`To` phone number) from incoming calls or webhooks.
  - Normalizes phone numbers to E.164 format (`+1XXXXXXXXXX`).
  - Performs high-speed lookup in Redis (`DIDs:Normalized -> TenantId/PersonaId`).
  - Falls back to PostgreSQL tenant repository on cache miss and populates Redis with 1-hour TTL.
- **`MediaStreamPump`:**
  - Upgrades incoming HTTP requests to WebSockets at `/media-stream`.
  - Parses incoming JSON media stream packets (`event: media`).
  - Buffers audio chunks into strictly timed 20ms frames.
  - Transmits audio frames downstream to the speech/voice pipeline with under 5ms jitter.
- **`GraphWebhookReceiver`:**
  - Handles Microsoft Graph subscription validation requests (`validationToken` query parameter).
  - Processes change notification payloads for Outlook messages, calendar events, and SharePoint document updates.

---

## 2. Hybrid Retrieval Engine Subsystem (`services/nexus-bridge`)

Located at `services/nexus-bridge`, this standalone FastAPI service operates on port 8090.

### Key Components:
- **`DocumentChunker` (`app/ingest.py`):**
  - Paragraph-boundary aware chunker.
  - Target window: 800 characters with 100 character sliding overlap.
  - Extracts metadata: `doc_id`, `tenant_id`, `source`, `author`, `department`, `page_number`.
- **`HybridVectorStore` (`app/vectorstore.py`):**
  - Implements abstract vectorstore interface with dual implementations: `PgVectorStore` and `QdrantVectorStore`.
  - Generates dense embeddings using `bge-m3` (1024 dimensions).
  - Maintains in-memory / inverted BM25 index for sparse keyword matching.
- **`ReciprocalRankFusion`:**
  - Blends dense semantic hits and lexical keyword hits without requiring score calibration:
    $$RRF\_Score(d) = \sum_{m \in M} \frac{1}{60 + rank_m(d)}$$
- **`GraphConnector` (`app/graph_connector.py`):**
  - Communicates with Microsoft Graph REST API v1.0.
  - Retrieves emails, calendar events, and SharePoint files scoped to delegated user permissions.
- **`DataverseConnector` (`app/dataverse.py`):**
  - Communicates with Microsoft Dynamics 365 Dataverse OData v4 endpoints (`/api/data/v9.2/`).
  - Performs entity lookups (leads, accounts, contacts) and patches records with AI-source provenance markers.

---

## 3. Core API & Multi-LLM Budget Router Subsystem (`services/api` & `services/ai_router`)

Located at `services/api` (port 8000) and `services/ai_router`.

### Key Components:
- **`NexusRouter` (`engine.py`):**
  - Replaces external routing proxies with a ~600-line self-contained, budgeted router.
  - Manages 5 model pools:
    1. **Ultra-Fast:** Groq Llama 3.1 8B, DeepSeek V3 (latency < 400ms).
    2. **Balanced:** Claude 3.5 Sonnet, GPT-4o Mini (standard Copilot generation).
    3. **High-Reasoning:** OpenAI o1/o3-mini, Claude 3.7 Sonnet (multi-hop analysis).
    4. **Economy:** Gemini 1.5 Flash, Mistral Small (background tasks).
    5. **Offline:** Ollama Qwen 2.5 14B, vLLM local (air-gapped / simulated).
- **`BudgetLedger`:**
  - Tracks monthly tenant spend against configured hard caps.
  - Soft warning trigger at 80% quota; automatic graceful degradation to Economy or offline simulation at 100%.
- **`ApprovalsManager` (`workspace.py`):**
  - Manages the lifecycle of record mutations: `PENDING` -> `APPROVED` | `DENIED` -> `COMMITTED`.
  - Exposes SSE stream for real-time notification to the Next.js workspace.

---

## 4. Web & Admin Surface Subsystem (`apps/web`)

Built with Next.js 15 App Router, React 19, and Tailwind CSS.

### Key Pages & Modules:
- **`/(workspace)/copilot`:** Natural language copilot chat interface with streaming markdown, interactive citation cards, and real-time cost/trace transparency footer.
- **`/(workspace)/my-docs`:** Document management interface displaying indexed SharePoint/OneDrive files with department flags and ingestion status.
- **`/(workspace)/approvals`:** Human-in-the-loop review dashboard showing before/after diffs for proposed Dataverse mutations.
- **`/(workspace)/governance`:** Department-level toggle panel for write tools, auto-approve limits, and scope definitions.
- **`/admin`:** SHIVAM enterprise console for tenant provisioning, LLM registry management, and system-wide cost analytics.
