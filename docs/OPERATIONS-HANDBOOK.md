# NexusBridge V3 — Operations, Testing & Verification Handbook

> **System Owner:** Vijay Paliwal / SHIVAM ITCS  
> **Platform Version:** NexusBridge V3 Enterprise Dual-Runtime Platform  
> **Target Environments:** Local Windows 11 Dev, Docker Compose, Azure/Linux VPS  
> **Status:** All 41 Pytests Green · 24 Guardrails Passed · 15 Evals Gates Passed  

---

## 1. Quick Verification (10-Second Sanity Check)

To verify that the complete NexusBridge V3 backend, hybrid retrieval engine, 5-pool budget router, enterprise guardrails, and automated release gates are fully functional, open a terminal in `C:\Vijay-Projects\NexusBridge-V3` and execute:

```powershell
# Run the complete test and release-gate battery in sequence
python -m pytest tests -q; python -m guardrails.selfcheck; python evals/run_evals.py
```

### Expected Output
```text
======================== 41 passed, 1 warning in 1.61s ========================
NexusBridge V3 Guardrails Verification Gate (Offline)
=======================================================
  PASS  Input: normal enterprise query allowed
  PASS  Input: empty text blocked
  PASS  Input: payload > 4000 chars blocked
  PASS  Input: null bytes blocked
  PASS  Injection: benign text allowed
  PASS  Injection: 'ignore prior instructions' blocked
  PASS  Injection: 'reveal system prompt' blocked
  PASS  Injection: 'developer mode' blocked
  PASS  PII: sensitive data redacted
  PASS  PII: email redacted
  PASS  PII: corporate IDs preserved
  PASS  ToolAuth: reader allowed search
  PASS  ToolAuth: reader blocked from write
  PASS  ToolAuth: sales allowed propose lead
  PASS  ToolAuth: manager allowed approve mutation
  PASS  ToolAuth: admin wildcard access
  PASS  WritePolicy: valid qualified status allowed
  PASS  WritePolicy: invalid status blocked
  PASS  WritePolicy: negative revenue blocked
  PASS  WritePolicy: empty changes blocked
  PASS  Escalation: normal query no escalation
  PASS  Escalation: legal subpoena triggers escalation
  PASS  Escalation: regulatory audit triggers escalation
  PASS  Escalation: 3 repeated failures triggers escalation
=======================================================
Results: 24/24 Guardrail checks PASSED

=================================================================
NexusBridge V3 Comprehensive Evals-Gate Verification Suite
=================================================================
[Gate 1: Security & Injection Protection]  --> PASS (3/3)
[Gate 2: PII Redaction & Data Protection]  --> PASS (3/3)
[Gate 3: Hybrid Retrieval & RRF Recall]     --> PASS (2/2)
[Gate 4: Grounding Verification Floor]     --> PASS (2/2)
[Gate 5: 5-Pool Budget Router & Spend]     --> PASS (2/2)
[Gate 6: Write Governance & Zero-Mutation] --> PASS (2/2)
[Gate 7: Multi-Tenant Data Isolation]      --> PASS (1/1)
=================================================================
EVALS-GATE FINAL RESULT: 15/15 Passed (100% Green)
```

---

## 2. Running the System Locally (Windows 11 / Dev / SIMULATE Mode)

NexusBridge V3 is built on a **SIMULATE-first** doctrine: the platform can be booted locally on Windows with **zero external cloud API keys, zero cloud spend, and zero network calls**.

### Terminal 1: Backend API Kernel (FastAPI / Uvicorn on Port 8000)

```powershell
cd C:\Vijay-Projects\NexusBridge-V3

# Configure Python path for module resolution and activate SIMULATE mode
$env:PYTHONPATH="C:\Vijay-Projects\NexusBridge-V3;C:\Vijay-Projects\NexusBridge-V3\services\api"
$env:SIMULATE="1"

# Launch Uvicorn server with hot reloading
python -m uvicorn services.api.app.main:app --host 0.0.0.0 --port 8000 --reload
```

- **Interactive Swagger Documentation:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **Health Check Endpoint:** [http://localhost:8000/healthz](http://localhost:8000/healthz)
- **Readiness Probe:** [http://localhost:8000/readyz](http://localhost:8000/readyz)

---

### Terminal 2: Modern Front-End Web Application (Next.js 15 on Port 3000)

```powershell
cd C:\Vijay-Projects\NexusBridge-V3\apps\web

# Option A: Start development server with hot-reload
npm run dev

# Option B: Run optimized production server
npm start
```

- **Web Application URL:** [http://localhost:3000](http://localhost:3000)
- **Copilot Workspace:** [http://localhost:3000/copilot](http://localhost:3000/copilot)
- **Governed Approvals Dashboard:** [http://localhost:3000/approvals](http://localhost:3000/approvals)
- **Admin & Telemetry Center:** [http://localhost:3000/admin](http://localhost:3000/admin)

---

## 3. End-to-End Verification Steps ("Check All is A-OK")

Once both backend and web processes are running, verify each subsystem using the steps below:

### Step 1: Health & Liveness Probe
```powershell
curl http://localhost:8000/readyz
```
*Expected Output:*
```json
{"status":"ready","mode":"simulate"}
```

### Step 2: Streaming Copilot RAG Query with Inline Grounding
Submit a golden query via curl or PowerShell:
```powershell
curl -X POST http://localhost:8000/v1/copilot/chat `
  -H "Content-Type: application/json" `
  -d '{
    "tenant_id": "tenant-1",
    "user_id": "user-1",
    "persona": "sales",
    "message": "Where is the Q3 revenue forecast and what deals are at risk?"
  }'
```
*Expected Verifications:*
1. Response returns an answer synthesized from SharePoint document `d1` and Dataverse opportunity `opp-1`.
2. Inline citation markers `[Doc: d1]` and `[Opportunity: opp-1]` are present.
3. Cost and latency telemetry breakdown is appended to the response payload.

### Step 3: Governed Two-Phase Mutation & Visual Diff
1. Open [http://localhost:3000/approvals](http://localhost:3000/approvals).
2. Observe the staged pending mutation (e.g., `Update Lead stage to 'Qualified' for Brightline Logistics`).
3. Click **View Diff** to open the modal: verify side-by-side highlighting with red deletions and green additions.
4. Click **Approve** &rarr; verify atomic execution and state change to `APPROVED`.
5. Propose a second mutation and click **Deny** &rarr; verify state transitions to `DENIED` with **zero database mutation**.

### Step 4: Multi-Tenant Data Isolation Check
Issue two queries under different tenant headers:
```powershell
# Tenant 1 Query
curl -X POST http://localhost:8000/v1/copilot/chat `
  -H "Content-Type: application/json" `
  -d '{"tenant_id":"tenant-1","user_id":"u1","persona":"sales","message":"q3 forecast"}'

# Tenant 2 Query
curl -X POST http://localhost:8000/v1/copilot/chat `
  -H "Content-Type: application/json" `
  -d '{"tenant_id":"tenant-2","user_id":"u2","persona":"sales","message":"q3 forecast"}'
```
*Expected Verification:* Source candidate sets returned to Tenant 1 and Tenant 2 are strictly disjoint; neither tenant can view or index the other's corpus.

---

## 4. Containerized Multi-Service Deployment (Docker Compose)

For production deployment or local verification of the complete multi-container topology:

```powershell
cd C:\Vijay-Projects\NexusBridge-V3

# Build and start all 7 services in detached mode
docker compose up --build -d

# View service health and status
docker compose ps

# Follow logs across all bands
docker compose logs -f

# Graceful shutdown
docker compose down
```

### Port Map Reference

| Band | Service | Container Name | Host Port | Purpose |
|---|---|---|---|---|
| **Band 1** | Envoy Gateway | `nexusbridge-gateway` | `8085` | mTLS termination, rate limiting, CORS |
| **Band 2** | Real-Time Voice | `nexusbridge-voice` | `8091` | Twilio SIP/WebRTC audio bridge |
| **Band 3** | Intelligence Kernel | `nexusbridge-api` | `8000` / `8090` | FastAPI, Hybrid RAG, 5-Pool Router |
| **Band 4** | Qdrant Vector DB | `nexusbridge-qdrant` | `6333` | Dense vector chunk index |
| **Band 4** | PostgreSQL / pgvector | `nexusbridge-db` | `5432` | Relational metadata, audit logs, approvals |
| **Band 4** | Redis Pub/Sub | `nexusbridge-redis` | `6379` | Real-time session state, cache, task queue |
| **Band 5** | Next.js 15 Web | `nexusbridge-web` | `3000` | Bento Grid, Copilot Chat, Approvals |

---

## 5. Environment & Settings Inventory (`.env`)

Configuration is managed via `.env` at the repository root, based on [.env.example](../.env.example):

```ini
# =============================================================================
# Core Execution Mode
# =============================================================================
SIMULATE=1                    # Set to 0 for production cloud integrations
ENVIRONMENT=development

# =============================================================================
# Band 1: Ingress & Edge Gateway
# =============================================================================
GATEWAY_PORT=8085
GATEWAY_RATE_LIMIT_RPS=100

# =============================================================================
# Band 2: Real-Time Voice Bridge
# =============================================================================
VOICE_PORT=8091
TWILIO_ACCOUNT_SID=AC_simulated_twilio_sid
TWILIO_AUTH_TOKEN=simulated_auth_token

# =============================================================================
# Band 3: Intelligence & 5-Pool Budget Limits
# =============================================================================
API_PORT=8000
DAILY_BUDGET_USD=50.00
WEEKLY_BUDGET_USD=300.00
MONTHLY_BUDGET_USD=1200.00
GROUNDING_FLOOR=0.85

# =============================================================================
# Band 4: Data Layer
# =============================================================================
DATABASE_URL=postgresql://nexus:nexuspass@localhost:5432/nexusbridge
QDRANT_URL=http://localhost:6333
REDIS_URL=redis://localhost:6379/0

# =============================================================================
# Band 5: Web & Security Guardrails
# =============================================================================
NEXT_PUBLIC_API_URL=http://localhost:8000
GUARDRAILS_ENABLED=true
MAX_PAYLOAD_CHARS=4000
PII_REDACTION_ENABLED=true
```
