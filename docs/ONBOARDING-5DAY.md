# NexusBridge V3 — 5-Day Engineer Onboarding Guide

> **Owner:** Vijay Paliwal / SHIVAM ITCS  
> **Target Audience:** New full-stack engineers, solution architects, and technical contributors  
> **Prerequisites:** Windows 11 / macOS / Linux, Python 3.12+, .NET 8 SDK, Node.js 18+  

---

## Overview

This 5-day onboarding path transitions you from initial repository checkout to deep architectural mastery of the **NexusBridge V3** dual-runtime platform.

---

## Day 1: Local Setup, Architecture & Zero-Credential Simulation

### Goals:
- Clone the repository and establish your local environment.
- Run the full evals-gate test suite and verify 29/29 tests pass.
- Understand the 5-band dual-runtime architecture.

### Action Items:
1. Follow [`deployment/WINDOWS-11-SETUP.md`](deployment/WINDOWS-11-SETUP.md) to set up Python and .NET 8.
2. Run the test suite:
   ```powershell
   python -m pytest tests -v
   ```
3. Inspect the architecture in [`ARCHITECTURE.md`](ARCHITECTURE.md) and [`FLOWCHARTS.md`](FLOWCHARTS.md).
4. Launch the local FastAPI core in simulate mode:
   ```powershell
   cd services\api
   python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
5. Send a simulated test query:
   ```powershell
   curl http://localhost:8000/healthz
   ```

---

## Day 2: .NET 8 Ingress Gateway & Edge Processing

### Goals:
- Build and run the `gateway-dotnet` edge service.
- Understand Twilio signature validation and WebSocket media streaming.
- Learn how incoming calls/webhooks resolve tenant DIDs.

### Action Items:
1. Navigate to `apps/gateway-dotnet` and build the project:
   ```powershell
   cd apps\gateway-dotnet
   dotnet build
   dotnet run
   ```
2. Inspect `Program.cs` and trace:
   - Twilio HMAC-SHA1 validation algorithm.
   - DID-to-Persona lookup in Redis with PostgreSQL fallback.
   - The `/media-stream` 20ms WebSocket frame buffer.
   - Microsoft Graph webhook `validationToken` response logic.

---

## Day 3: Hybrid RAG, Chunking & FastMCP Tool Server

### Goals:
- Master the standalone `services/nexus-bridge` engine.
- Understand paragraph-aware chunking and Reciprocal Rank Fusion ($k=60$).
- Explore the FastMCP tool definitions and guardrail policies.

### Action Items:
1. Inspect `services/nexus-bridge/app/ingest.py` (chunking mechanics).
2. Inspect `services/nexus-bridge/app/vectorstore.py` (Qdrant & pgvector RRF fusion).
3. Test the search endpoint:
   ```powershell
   python services/nexus-bridge/app/main.py
   ```
4. Read [`rag/RAGFLOW-INFORMED-BUILD.md`](rag/RAGFLOW-INFORMED-BUILD.md) to understand the dense + sparse hybrid fusion strategy.

---

## Day 4: 5-Pool AI Budget Router & Write Governance

### Goals:
- Study the self-contained multi-LLM router in `services/ai_router/engine.py`.
- Understand the 5 model pools (Ultra-Fast, Balanced, High-Reasoning, Economy, Offline).
- Understand how human-in-the-loop approvals safeguard Dataverse from hallucinations.

### Action Items:
1. Read [`architecture/WRITE-GOVERNANCE.md`](architecture/WRITE-GOVERNANCE.md).
2. Trace the approval lifecycle:
   - Tool call intercepted -> `ApprovalIntent` emitted -> Visual diff displayed -> Affirmative approval -> Dataverse committed.
3. Review `tests/test_budget_router.py` to see budget fallback and hard caps in action.

---

## Day 5: Next.js 15 Copilot Workspace & Deployment

### Goals:
- Launch the Next.js 15 App Router frontend (`apps/web`).
- Interact with Copilot Chat, interactive citation cards, and visual diff approvals.
- Review production Docker Compose stack and deployment procedures.

### Action Items:
1. Launch the web application:
   ```powershell
   cd apps\web
   npm install
   npm run dev
   ```
2. Navigate to `http://localhost:3000` in your browser.
3. Test the Copilot Chat workspace and review the before/after visual diff in `/approvals`.
4. Review [`deployment/VPS-DEPLOYMENT.md`](deployment/VPS-DEPLOYMENT.md) for production rollouts.
