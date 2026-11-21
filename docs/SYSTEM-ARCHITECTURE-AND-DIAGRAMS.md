# NexusBridge V3 — Comprehensive System Architecture, Runtime & Structural Blueprint

> **System Owner:** Vijay Paliwal / SHIVAM ITCS  
> **Platform Version:** NexusBridge V3 Enterprise Dual-Runtime Platform  
> **Target Audience:** Enterprise Solution Architects, Security Reviewers, Core Developers  
> **Status:** Production-Ready & Tested (41/41 Pytests Green · 24 Guardrails Passed · 15 Evals Gates Passed)  

---

## Table of Contents
1. [Executive System Topology & 5-Band Architecture](#1-executive-system-topology--5-band-architecture)
2. [Module Connections & Inter-Service Data Contracts](#2-module-connections--inter-service-data-contracts)
3. [Runtime Execution Lifecycles](#3-runtime-execution-lifecycles)
   - [3.1 Read Path: Hybrid RAG & Synthesis Flow](#31-read-path-hybrid-rag--synthesis-flow)
   - [3.2 Write Path: Governed Two-Phase Commit Lifecycle](#32-write-path-governed-two-phase-commit-lifecycle)
4. [State Machine Diagrams](#4-state-machine-diagrams)
   - [4.1 Copilot Query Execution State Machine](#41-copilot-query-execution-state-machine)
   - [4.2 Mutation Approval State Machine](#42-mutation-approval-state-machine)
   - [4.3 5-Pool Budget Router State Machine](#43-5-pool-budget-router-state-machine)
5. [Result-Coming Payload & Telemetry Structure](#5-result-coming-payload--telemetry-structure)
6. [Extensibility & Modification Architecture](#6-extensibility--modification-architecture)
   - [6.1 Adding a New AI Model or Provider](#61-adding-a-new-ai-model-or-provider)
   - [6.2 Adding a New Enterprise Knowledge Source](#62-adding-a-new-enterprise-knowledge-source)
   - [6.3 Adding a Custom Guardrail Policy](#63-adding-a-custom-guardrail-policy)
   - [6.4 Adding a Front-End Bento Surface Card](#64-adding-a-front-end-bento-surface-card)

---

## 1. Executive System Topology & 5-Band Architecture

NexusBridge V3 is organized across **5 functional bands** designed to isolate ingress, real-time voice, cognitive reasoning, data persistence, and governed human interaction:

```mermaid
flowchart TB
    subgraph IngressClients["Enterprise Surfaces & Ingress"]
        C1["Next.js 15 Web Portal\n(Port 3000)"]
        C2["Enterprise Phone / SIP\n(Twilio Trunking)"]
        C3["Microsoft Teams Bot\n(Adaptive Cards)"]
        C4["Direct API / Webhook Callers\n(REST / SSE)"]
    end

    subgraph Band1["Band 1: Edge Ingress Gateway (.NET 8 / Envoy — Port 8085)"]
        GW["mTLS Ingress Proxy"]
        RL["Token Bucket Rate Limiter\n(100 RPS / Tenant)"]
        SIG["Twilio / Webhook Signature Verifier"]
        TEN["Tenant ID JWT Extractor"]
        GW --> RL --> SIG --> TEN
    end

    subgraph Band2["Band 2: Real-Time Voice Bridge (Python / WebSockets — Port 8091)"]
        WS["WebSocket Audio Streamer\n(20ms Frames)"]
        VAD["Silero Voice Activity Detector"]
        STT["Streaming Speech-to-Text"]
        TTS["Streaming Text-to-Speech\n(24kHz PCM)"]
        WS <--> VAD --> STT
        TTS --> WS
    end

    subgraph Band3["Band 3: Intelligence & Governance Kernel (Python 3.14 — Ports 8000 / 8090)"]
        API["FastAPI Orchestrator (:8000)"]
        GRD["Zero-Network Guardrails Engine"]
        QP["Intent Planner & Dispatcher"]
        HYB["Hybrid RAG Core (:8090)\n(bge-m3 + BM25 RRF)"]
        RER["Cross-Encoder Reranker\n(bge-reranker-v2-m3)"]
        GCHK["Grounding Verifier\n(>= 85% Floor)"]
        ROUT["5-Pool Dynamic Budget Router"]
        APPR["Governed Two-Phase Write Broker"]
        FAST["FastMCP Tool Server\n(StdIO / HTTP)"]

        API --> GRD --> QP
        QP -->|Read Intent| HYB
        HYB --> RER --> ROUT --> GCHK --> API
        QP -->|Write Intent| FAST --> APPR
    end

    subgraph Band4["Band 4: Data & Persistence Spine (Ports 5432, 6333, 6379)"]
        PG[("PostgreSQL 16 + pgvector (:5432)\n• Tenant Metadata\n• Approval Audit Logs\n• Vector Chunks")]
        QD[("Qdrant Vectorstore (:6333)\n• Tenant Collections\n• Payload Filtering")]
        RD[("Redis 7 Cache (:6379)\n• Session Contexts\n• Budget Ledgers\n• Pub/Sub Bus")]
    end

    subgraph Band5["Band 5: Enterprise Systems of Record"]
        DV["Microsoft Dataverse / Dynamics 365\n(OData v9.2 Leads, Cases, Accounts)"]
        SPO["Microsoft SharePoint & OneDrive\n(Decks, Policies, Contracts)"]
        ONE["Microsoft OneNote\n(Team & Meeting Notes)"]
    end

    IngressClients --> GW
    C2 --> WS
    TEN --> API
    STT --> API
    API --> TTS
    HYB --> QD & PG & SPO & ONE
    APPR --> PG
    APPR -->|On Human Sign-Off| DV
    ROUT <--> RD
    API <--> RD
```

---

## 2. Module Connections & Inter-Service Data Contracts

The codebase is divided into modular, decoupled packages inside `services/`, `guardrails/`, `evals/`, and `apps/web`:

```mermaid
graph LR
    subgraph Frontend["apps/web"]
        P_HOME["/ (Bento Grid)"]
        P_COP["/copilot (Chat)"]
        P_APP["/approvals (Diffs)"]
        P_DOC["/documents (Corpus)"]
        P_ADM["/admin (Telemetry)"]
    end

    subgraph BackendAPI["services/api"]
        M_APP["app/main.py\n(FastAPI Routes)"]
        M_COPILOT["app/copilot.py\n(Chat Endpoints)"]
        M_APPROVALS["app/approvals.py\n(Approval Endpoints)"]
        M_ADMIN["app/admin.py\n(Budget & Config)"]
    end

    subgraph Kernel["services/nexus_bridge"]
        K_PLAN["query_planner.py\n(Intent Classifier)"]
        K_RET["retriever.py\n(Dense+Sparse Search)"]
        K_SYN["synthesizer.py\n(Grounded Generation)"]
        K_APP["approvals.py\n(Two-Phase Broker)"]
    end

    subgraph Budget["services/ai_router"]
        B_ENG["engine.py\n(5-Pool Routing Logic)"]
        B_LED["ledger.py\n(USD Spend Tracker)"]
    end

    subgraph Safety["guardrails/"]
        G_INP["input_validation/"]
        G_INJ["prompt_injection/"]
        G_PII["pii_redaction/"]
        G_TOOL["tool_authorization/"]
        G_WRT["write_policies/"]
        G_ESC["escalation_policies/"]
    end

    subgraph Common["services/common"]
        C_CFG["config.py\n(Type-Safe .env Parser)"]
    end

    Frontend -- REST / SSE --> BackendAPI
    BackendAPI --> Common
    Kernel --> Common
    Budget --> Common
    BackendAPI --> Safety
    BackendAPI --> Kernel
    Kernel --> Budget
```

### Module Interface Contracts

| Calling Module | Target Module | Protocol / Interface | Data Schema Transferred |
|---|---|---|---|
| `apps/web` | `services/api` | HTTP REST / Server-Sent Events | `CopilotChatRequest` &rarr; `SSE Stream<StreamChunk>` |
| `services/api` | `guardrails/` | Direct Python in-process call | `InputPayload` &rarr; `Decision(action, redacted_text, reason)` |
| `services/api` | `services/nexus_bridge` | In-memory Dependency Injection | `RetrievalPlan(sources, filters, k)` |
| `services/nexus_bridge` | `services/ai_router` | Typed Function Call | `InferenceRequest(tier, prompt)` &rarr; `InferenceResult(text, cost, latency)` |
| `services/nexus_bridge` | `services/mcp` | FastMCP Tool Protocol | `ToolCall(name, params)` &rarr; `MutationIntent(pending_id, diff)` |

---

## 3. Runtime Execution Lifecycles

### 3.1 Read Path: Hybrid RAG & Synthesis Flow

The diagram below tracks a query from the moment an enterprise user submits it until verified tokens stream back into the user interface:

```mermaid
sequenceDiagram
    autonumber
    actor User as Enterprise User
    participant Web as Next.js Web Portal
    participant API as FastAPI Ingress (:8000)
    participant Guard as Guardrails Engine
    participant Plan as Query Planner
    participant Dense as Qdrant Vectorstore
    participant Sparse as BM25 Lexical Index
    participant RRF as Reciprocal Rank Fusion
    participant Router as 5-Pool Budget Router
    participant LLM as Target LLM (GPT-4o/Claude)

    User->>Web: Submits: "Where is the Q3 forecast and what deals are at risk?"
    Web->>API: POST /v1/copilot/chat (tenant_id, message)
    API->>Guard: Validate Input & Check Injection & Sanitize PII
    alt Malicious Prompt or PII Found
        Guard-->>API: Decision: BLOCK or REDACT
        API-->>Web: Error response or sanitized query
    else Query Clean
        Guard-->>API: Decision: ALLOW
    end
    API->>Plan: plan_query(message, persona)
    Plan-->>API: Plan: Search SharePoint (docs) + Dataverse (opps)
    
    par Parallel Retrieval
        API->>Dense: Query dense vectors (k=20)
        Dense-->>API: Return dense hit list
    and
        API->>Sparse: Query BM25 keywords (k=20)
        Sparse-->>API: Return sparse hit list
    end

    API->>RRF: Fuse candidates (k=60 formula)
    RRF-->>API: Return top-5 unified context slices
    
    API->>Router: Select model pool & check budget hard caps
    Router-->>API: Selected: Tier 1 (GPT-4o / Claude 3.5 Sonnet)
    
    API->>LLM: Stream prompt with context chunks + citation contract
    LLM-->>API: Yield streaming response tokens with [Doc: d1] markers
    API-->>Web: SSE Stream chunk by chunk
    
    API->>Router: Log token consumption ($0.00062) to Redis BudgetLedger
    API-->>Web: SSE Final Event: {sources: [...], cost_usd: 0.00062, latency_ms: 142}
    Web-->>User: Render formatted markdown + interactive citation pills
```

---

### 3.2 Write Path: Governed Two-Phase Commit Lifecycle

NexusBridge V3 guarantees that the LLM **cannot mutate production enterprise records without explicit human authorization**:

```mermaid
sequenceDiagram
    autonumber
    actor User as Sales Rep
    participant Copilot as Copilot Assistant
    participant Broker as Two-Phase Approval Broker
    participant DB as Postgres Approval Store
    actor Manager as Sales Manager
    participant Web as Approvals Dashboard (/approvals)
    participant CRM as Microsoft Dataverse (D365)

    User->>Copilot: "Update Brightline Logistics lead stage to Qualified"
    Copilot->>Broker: propose_mutation(tool="update_lead", payload={lead_id: "lead-1", stage: "Qualified"})
    Broker->>Broker: Fetch current record state & compute before/after diff
    Broker->>DB: Insert record state = PENDING, snapshot_diff, expires_in = 24h
    DB-->>Broker: Staged approval_id = "appr-8821"
    Broker-->>Copilot: Proposal staged awaiting sign-off
    Copilot-->>User: "Lead update proposed (ID: appr-8821). Awaiting manager approval."

    Manager->>Web: Opens /approvals dashboard
    Web->>DB: GET /v1/approvals?status=PENDING
    DB-->>Web: Return pending proposals list
    Manager->>Web: Clicks "View Diff"
    Web-->>Manager: Displays side-by-side modal (Red: Lead, Green: Qualified)

    alt Manager Denies
        Manager->>Web: Clicks "Deny"
        Web->>Broker: POST /v1/approvals/appr-8821/decide {approve: false}
        Broker->>DB: UPDATE status = DENIED, decided_by = Manager
        Broker-->>Web: Mutation canceled. ZERO database writes executed.
    else Manager Approves
        Manager->>Web: Clicks "Approve"
        Web->>Broker: POST /v1/approvals/appr-8821/decide {approve: true}
        Broker->>CRM: PATCH /api/data/v9.2/leads(lead-1) (Atomic commit)
        CRM-->>Broker: HTTP 204 No Content (Success)
        Broker->>DB: UPDATE status = COMMITTED, committed_at = NOW()
        Broker-->>Web: Mutation committed successfully.
    end
```

---

## 4. State Machine Diagrams

### 4.1 Copilot Query Execution State Machine

```mermaid
stateDiagram-v2
    [*] --> Idle: Client connection opened
    Idle --> IngressGuard: User sends message payload
    
    state IngressGuard {
        [*] --> InputCheck
        InputCheck --> InjectionScan: Length < 4000 chars & No Null Bytes
        InjectionScan --> PIIRedaction: Clean of Jailbreaks
        PIIRedaction --> Approved: Sensitive PII masked
    }

    IngressGuard --> RefusedSecurity: Guardrail BLOCK triggered
    IngressGuard --> Planning: Guardrail ALLOW
    
    state Planning {
        [*] --> ClassifyIntent
        ClassifyIntent --> ReadIntent: Question / Retrieval
        ClassifyIntent --> WriteIntent: Mutation proposal
    }

    Planning --> Retrieving: Read Intent
    Planning --> ProposalStaging: Write Intent
    
    state Retrieving {
        [*] --> ParallelSearch
        ParallelSearch --> DenseHits
        ParallelSearch --> SparseHits
        DenseHits --> ReciprocalFusion
        SparseHits --> ReciprocalFusion
        ReciprocalFusion --> Reranking
    }

    Retrieving --> GroundingCheck: Top 5 candidate slices
    
    state GroundingCheck {
        [*] --> ScoreConfidence
        ScoreConfidence --> Grounded: Confidence >= 85%
        ScoreConfidence --> Ungrounded: Confidence < 85%
    }

    GroundingCheck --> StreamingSynthesis: Grounded
    GroundingCheck --> RefusedHallucination: Ungrounded
    
    StreamingSynthesis --> Completed: Stream closed & telemetry recorded
    ProposalStaging --> Completed: Staged approval returned
    RefusedSecurity --> Completed: Error response delivered
    RefusedHallucination --> Completed: Refusal message delivered
    Completed --> [*]
```

---

### 4.2 Mutation Approval State Machine

```mermaid
stateDiagram-v2
    [*] --> Proposed: AI triggers tool write action
    Proposed --> DiffComputed: Capture current state & calculate diff
    DiffComputed --> PendingReview: Record persisted with PENDING status
    
    state PendingReview {
        [*] --> Unread: Appears in /approvals queue
        Unread --> UnderInspection: Manager opens diff viewer
    }

    PendingReview --> Expired: Time > 24 hours without decision
    PendingReview --> Denied: Manager clicks "Deny"
    PendingReview --> Approved: Manager clicks "Approve"
    
    Denied --> ZeroMutationRollback: Target DB untouched. Audit sealed.
    Approved --> CommittingToDataverse: Execute OData PATCH
    
    CommittingToDataverse --> Committed: HTTP 204 received from Dataverse
    CommittingToDataverse --> FailedCommit: Network/Conflict error
    
    ZeroMutationRollback --> [*]
    Committed --> [*]
    FailedCommit --> [*]
    Expired --> [*]
```

---

### 4.3 5-Pool Budget Router State Machine

```mermaid
stateDiagram-v2
    [*] --> IdleCheck: Query request received
    IdleCheck --> CheckingLedger: Retrieve current spend in USD from Redis
    
    state CheckingLedger {
        [*] --> CheckDailyLimit: Daily spend < $50.00?
        CheckDailyLimit --> CheckMonthlyLimit: Monthly spend < $1200.00?
    }

    CheckingLedger --> NormalPoolSelection: Spend < 80% of limit
    CheckingLedger --> SoftWarningZone: Spend between 80% and 99.9%
    CheckingLedger --> HardCapBreach: Spend >= 100% of budget limit

    state NormalPoolSelection {
        [*] --> EvaluateTask
        EvaluateTask --> FlagshipPool: Complex multi-hop reasoning (Tier 1)
        EvaluateTask --> BalancedPool: Standard Copilot dialogue (Tier 3)
        EvaluateTask --> FastPool: Embeddings / Quick summaries (Tier 4)
    }

    SoftWarningZone --> BalancedPool: Downgrade Tier 1 to Tier 3
    HardCapBreach --> OfflineOrRefusal: Downgrade to Tier 5 (Local Edge / Refuse)

    NormalPoolSelection --> ExecutingInference
    SoftWarningZone --> ExecutingInference
    OfflineOrRefusal --> ExecutingInference

    state ExecutingInference {
        [*] --> DispatchModel
        DispatchModel --> RecordSpend: Compute tokens * unit_price
        RecordSpend --> AppendTelemetry: Update Redis ledger
    }

    ExecutingInference --> [*]
```

---

## 5. Result-Coming Payload & Telemetry Structure

Every response emitted by the NexusBridge V3 backend (whether via SSE stream or REST payload) conforms to a strict, structured contract providing content, citations, and execution telemetry:

```json
{
  "id": "chatcmpl-9f82d1c4",
  "object": "copilot.chat.completion",
  "created": 1732174800,
  "model": "gpt-4o-2024-08-06",
  "content": "According to the SharePoint Q3 deck [Doc: d1], enterprise revenue grew by 18.4% quarter-over-quarter. However, Dataverse record [Opportunity: opp-1] indicates the Brightline Logistics deal ($120k) is currently stalled at Stage 3 awaiting SLA sign-off.",
  "grounding": {
    "is_grounded": true,
    "confidence_score": 0.94,
    "unsupported_claims": 0,
    "floor_threshold": 0.85
  },
  "sources": [
    {
      "citation_id": "d1",
      "type": "sharepoint_document",
      "title": "Q3_Enterprise_Financial_Review.pdf",
      "author": "Sarah Jenkins",
      "url": "https://shivamitcs.sharepoint.com/finance/Q3_Review.pdf",
      "excerpt": "Total Q3 revenue reached $4.2M, representing an 18.4% QoQ increase across enterprise software lines.",
      "relevance_score": 0.92
    },
    {
      "citation_id": "opp-1",
      "type": "dataverse_opportunity",
      "title": "Brightline Logistics Expansion",
      "entity_id": "opp-1",
      "url": "https://org88.crm.dynamics.com/main.aspx?etn=opportunity&id=opp-1",
      "excerpt": "Stage: 3-Proposal; Probability: 60%; Amount: $120,000; Stalled reason: Legal SLA review.",
      "relevance_score": 0.88
    }
  ],
  "telemetry": {
    "pool_tier": "tier_1_flagship",
    "prompt_tokens": 842,
    "completion_tokens": 128,
    "total_tokens": 970,
    "cost_usd": 0.00062,
    "latency_ms": 142.8,
    "budget_remaining_usd": 48.34
  }
}
```

---

## 6. Extensibility & Modification Architecture

NexusBridge V3 is built with clean interfaces to allow rapid extension without modifying core engine files.

### 6.1 Adding a New AI Model or Provider
To integrate a new model (e.g., DeepSeek-R1 or Anthropic Claude 3.7):
1. Open [services/ai_router/engine.py](file:///c:/Vijay-Projects/NexusBridge-V3/services/ai_router/engine.py).
2. Register the model specification in the `MODEL_REGISTRY` dict:
   ```python
   MODEL_REGISTRY["deepseek-r1"] = ModelSpec(
       pool_tier=PoolTier.TIER_2_REASONING,
       cost_per_1k_input=0.00055,
       cost_per_1k_output=0.00219,
       max_context_tokens=64000,
       supports_streaming=True
   )
   ```
3. Update `.env` with provider API keys if running outside SIMULATE mode.

### 6.2 Adding a New Enterprise Knowledge Source
To integrate a new data repository (e.g., Jira, Confluence, or Salesforce):
1. Create a connector under `services/nexus_bridge/connectors/`.
2. Implement the standard `KnowledgeConnector` interface:
   ```python
   class JiraConnector(KnowledgeConnector):
       async def search(self, tenant_id: str, query: str, top_k: int = 10) -> list[DocumentChunk]:
           ...
   ```
3. Register the connector in `services/nexus_bridge/retriever.py`. Candidates will automatically pass through Reciprocal Rank Fusion (RRF).

### 6.3 Adding a Custom Guardrail Policy
To add a proprietary domain compliance policy (e.g., blocking medical advice or export-controlled terms):
1. Create a new validator file under [guardrails/](file:///c:/Vijay-Projects/NexusBridge-V3/guardrails/) (e.g., `guardrails/compliance/validator.py`).
2. Implement the `validate(payload: str)` function returning a typed `Decision`:
   ```python
   def validate_compliance(text: str) -> Decision:
       if contains_restricted_term(text):
           return Decision(Action.BLOCK, reason="Export-control keyword detected")
       return Decision(Action.ALLOW)
   ```
3. Register the validator in `guardrails/core.py`. It will immediately be included in `guardrails.selfcheck`.

### 6.4 Adding a Front-End Bento Surface Card
To add a new tile to the homepage Bento grid:
1. Open [apps/web/app/page.tsx](file:///c:/Vijay-Projects/NexusBridge-V3/apps/web/app/page.tsx).
2. Add a new `<motion.div>` block with the class `.glass-card-interactive`:
   ```tsx
   <motion.div 
     whileHover={{ y: -4 }}
     className="glass-card-interactive p-6 rounded-2xl md:col-span-1 border border-white/10"
   >
     {/* Custom Tile Component Content */}
   </motion.div>
   ```
3. Rebuild with `npm run build` inside `apps/web`.
