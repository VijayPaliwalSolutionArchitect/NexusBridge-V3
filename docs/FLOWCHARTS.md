# NexusBridge V3 — System Flowcharts (Mermaid Diagrams)

> **Owner:** Vijay Paliwal / SHIVAM ITCS  
> **Platform Version:** NexusBridge V3 Enterprise Dual-Runtime Platform  
> **Renders natively on:** GitHub, VS Code, and Obsidian Markdown Preview  

---

## 1. Full-System End-to-End Architecture Flowchart

```mermaid
flowchart TD
    User([Enterprise User / Caller]) --> Ingress

    subgraph Band1 ["Band 1: Edge & Ingress Gateway (.NET 8 LTS — Port 8085)"]
        Ingress[Gateway Ingress]
        TwilioSec{Twilio Signature Valid?}
        DIDRoute[DID-to-Persona Lookup via Redis]
        MediaWS[WebSocket Media Pump 20ms Frame Buffer]
        GraphHook[Microsoft Graph Webhook Receiver]
        D365Hook[Dataverse Event Receiver]

        Ingress -->|Phone Call / Audio| TwilioSec
        TwilioSec -->|Valid| DIDRoute
        TwilioSec -->|Invalid| Reject[401 Unauthorized]
        DIDRoute --> MediaWS
        Ingress -->|Graph Subscription| GraphHook
        Ingress -->|D365 Business Event| D365Hook
    end

    subgraph Band2 ["Band 2: Voice & Telephony Runtime (Port 8091)"]
        VAD[Silero VAD Voice Detection]
        STT[Deepgram Streaming STT]
        TTS[Cartesia / ElevenLabs TTS]
        AudioOut[Audio Outbound Stream]

        MediaWS --> VAD
        VAD -->|Speech Detected| STT
        STT -->|Transcribed Text| CoreAPI
        TTS --> AudioOut
        AudioOut --> MediaWS
    end

    subgraph Band3 ["Band 3: Intelligence & Integrations (Ports 8000 / 8090)"]
        CoreAPI[FastAPI Core Router :8000]
        Planner[Query Planner & Intent Classifier]
        BudgetRouter[5-Pool AI Budget Router]
        HybridEngine[Hybrid RAG Engine :8090]
        DenseSearch[Dense Search bge-m3]
        SparseSearch[Sparse BM25 Search]
        RRF[Reciprocal Rank Fusion k=60]
        Reranker[Cross-Encoder Reranker]
        MCP[FastMCP Tool Server]

        CoreAPI --> Planner
        Planner -->|Read Query| HybridEngine
        Planner -->|Write Action| MCP
        HybridEngine --> DenseSearch
        HybridEngine --> SparseSearch
        DenseSearch --> RRF
        SparseSearch --> RRF
        RRF --> Reranker
        Reranker --> BudgetRouter
        BudgetRouter -->|Synthesized Grounded Answer| CoreAPI
        BudgetRouter -->|TTS Audio Payload| TTS
    end

    subgraph Band4 ["Band 4: Data & Persistence (Ports 5432, 6333, 6379)"]
        Postgres[(PostgreSQL 16 + pgvector)]
        Qdrant[(Qdrant Vector DB)]
        Redis[(Redis 7 Cache & Sessions)]

        DenseSearch --> Qdrant
        DenseSearch --> Postgres
        DIDRoute --> Redis
        CoreAPI --> Postgres
        CoreAPI --> Redis
    end

    subgraph Band5 ["Band 5: Client Workspace & Admin (Next.js 15 — Port 3000)"]
        CopilotUI[Copilot Chat Interface]
        ApprovalsUI[Visual Diff Approvals Inbox]
        AdminUI[Enterprise Admin Console]

        CopilotUI <--> CoreAPI
        ApprovalsUI <--> CoreAPI
        AdminUI <--> CoreAPI
    end

    MCP -->|Propose Mutation| ApprovalsUI
    ApprovalsUI -->|Human Approval| Postgres
```

---

## 2. Hybrid RAG & Cross-Source Synthesis Flowchart

```mermaid
flowchart TD
    Q[User Query: 'brightline logistics lead status'] --> QP[Query Planner]
    
    QP -->|Leg 1: Vectorstore| VEC[Qdrant / pgvector Collections]
    QP -->|Leg 2: Document Index| BM25[BM25 Keyword Index]
    QP -->|Leg 3: Live Connectors| CONN[Graph & Dataverse Connectors]

    VEC -->|Top 20 Dense Hits| FUSE[Reciprocal Rank Fusion k=60]
    BM25 -->|Top 20 Sparse Hits| FUSE
    CONN -->|Live SPO & CRM Records| FUSE

    FUSE -->|Unified Candidate List| RERANK[bge-reranker-v2-m3]
    RERANK -->|Top 5 Context Slices| GC{Grounding Check: Score >= 0.15?}

    GC -->|Yes: Grounded| GEN[LLM Synthesis with Inline Citations]
    GC -->|No: Ungrounded| REF[Graceful Refusal: 'Information not found in tenant corpus']

    GEN --> CARD[Generate Click-Through Source Cards]
    CARD --> RESP[Stream to Client with Cost & Trace Footer]
```

---

## 3. 5-Pool Multi-LLM Budget Routing Flowchart

```mermaid
flowchart TD
    REQ[Inference Request] --> BL{Budget Check: Spend < Monthly Hard Cap?}
    
    BL -->|Within Budget| PSEL[Evaluate Task & Select Preferred Pool]
    BL -->|Exceeded Cap| DEGRADE[Force Fallback to Economy or Offline Pool]

    PSEL -->|Voice Turn / Slot Filling| P1[Ultra-Fast: Groq Llama 3.1 8B]
    PSEL -->|Standard Copilot Chat| P2[Balanced: Claude 3.5 Sonnet / GPT-4o-mini]
    PSEL -->|Complex Multi-Hop Reasoning| P3[High-Reasoning: OpenAI o1 / o3-mini]
    PSEL -->|Offline / Air-Gapped| P4[Offline: Ollama Qwen 2.5 14B]

    P1 -->|Timeout / Rate Limit| P2
    P2 -->|Budget Warning 80%| P5[Economy: Gemini 1.5 Flash]
    P3 -->|Rate Limit| P2
    DEGRADE --> P5

    P1 & P2 & P3 & P4 & P5 --> REC[Record Token Usage & USD Spend in BudgetLedger]
    REC --> TRACE[Append Trace ID & Execution Time to Response]
```

---

## 4. Human-in-the-Loop Write Approval Lifecycle

```mermaid
stateDiagram-v2
    [*] --> ToolInvoked: Copilot proposes write action (e.g. create_lead)
    ToolInvoked --> DenyByDefault: FastMCP interceptor checks policy
    DenyByDefault --> PendingApproval: Snapshot before/after diff & insert approval record
    
    state PendingApproval {
        [*] --> InReview: Notification badge displayed in /approvals
        InReview --> Inspection: Approver views highlighted diff
    }

    PendingApproval --> Denied: Approver clicks 'Deny'
    PendingApproval --> Approved: Approver clicks 'Approve'
    
    Denied --> MutationCanceled: Zero mutations committed to CRM. Audit record sealed.
    Approved --> CommittingToCRM: Authoritative PATCH to Dataverse OData endpoint
    CommittingToCRM --> Committed: 204 No Content received. Record updated.
    
    MutationCanceled --> [*]
    Committed --> [*]
```
