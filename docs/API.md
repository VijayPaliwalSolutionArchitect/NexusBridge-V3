# NexusBridge V3 — API Specification & Integration Contracts

> **Owner:** Vijay Paliwal / SHIVAM ITCS  
> **API Version:** v1.0 (Enterprise Dual-Runtime)  
> **Base URL:** `http://localhost:8000/v1` (Core API) · `http://localhost:8085` (Gateway) · `http://localhost:8090` (Nexus-Bridge)  

---

## 1. Gateway Endpoints (.NET 8 — Port 8085)

### `GET /health` & `GET /ready`
- **Purpose:** Infrastructure liveness and readiness probes for Docker/Kubernetes.
- **Response:** `200 OK` with JSON `{"status": "Healthy", "service": "NexusGateway", "timestamp": "..."}`.

### `POST /api/webhooks/twilio/voice`
- **Purpose:** Inbound Twilio voice webhook.
- **Headers:** `X-Twilio-Signature` (HMAC-SHA1).
- **Body (form-urlencoded):** `CallSid`, `From`, `To`, `CallStatus`.
- **Response:** `200 OK` with TwiML `<Response><Connect><Stream url="wss://gateway/media-stream" /></Connect></Response>`.

### `POST /api/webhooks/graph-notification`
- **Purpose:** Microsoft Graph lifecycle change notifications.
- **Query Params (during subscription creation):** `validationToken` (echoed back with `200 text/plain`).
- **Body (during change notifications):**
  ```json
  {
    "value": [
      {
        "subscriptionId": "sub-123",
        "changeType": "updated",
        "resource": "Users/user@domain.com/Messages/msg-456",
        "resourceData": { "@odata.type": "#Microsoft.Graph.Message", "id": "msg-456" }
      }
    ]
  }
  ```

---

## 2. Copilot & Workspace Endpoints (FastAPI — Port 8000)

### `POST /v1/copilot/chat`
- **Purpose:** Natural language Copilot chat query with hybrid grounding.
- **Request Body:**
  ```json
  {
    "message": "Where is the Q3 revenue forecast doc?",
    "tenant_id": "tenant-1",
    "user_id": "user-1",
    "persona": "sales",
    "department": "Finance",
    "stream": false
  }
  ```
- **Response (`200 OK`):**
  ```json
  {
    "answer": "The Q3 revenue forecast is located in SharePoint under Finance > Forecasts > Q3_Revenue_Forecast.xlsx [Doc: d1]. Preliminary projections indicate a 14% increase in ARR.",
    "sources": [
      {
        "id": "d1",
        "title": "Q3 Revenue Forecast.xlsx",
        "source": "sharepoint",
        "path": "sites/finance/documents/Q3_Revenue_Forecast.xlsx",
        "excerpt": "Preliminary Q3 Revenue projections demonstrate 14% increase across North American Enterprise leads.",
        "relevance": 0.94
      }
    ],
    "cost": {
      "total_usd": 0.00042,
      "prompt_tokens": 340,
      "completion_tokens": 48
    },
    "trace_id": "tr-7f88a91c",
    "model_used": "claude-3-5-sonnet"
  }
  ```

### `GET /v1/workspace/documents`
- **Purpose:** Retrieve indexed documents scoped to the caller's tenant and department.
- **Headers:** `Authorization: Bearer <jwt-token>`
- **Response (`200 OK`):**
  ```json
  {
    "documents": [
      {
        "id": "doc-001",
        "title": "Brightline Logistics Account Strategy.docx",
        "source": "sharepoint",
        "department": "Sales",
        "indexed_at": "2026-11-20T14:32:00Z",
        "size_bytes": 48920,
        "is_sensitive": false
      }
    ]
  }
  ```

### `GET /v1/approvals`
- **Purpose:** List pending and completed write mutation approvals.
- **Response (`200 OK`):**
  ```json
  {
    "approvals": [
      {
        "id": "appr-8821",
        "tenant_id": "tenant-1",
        "entity_type": "lead",
        "entity_id": "lead-101",
        "action": "UPDATE",
        "status": "PENDING",
        "proposed_by": "user-1",
        "before": { "status": "Open - Not Contacted", "revenue": 100000 },
        "after": { "status": "Qualified", "revenue": 125000 },
        "created_at": "2026-11-21T09:15:00Z"
      }
    ]
  }
  ```

### `POST /v1/approvals/resolve`
- **Purpose:** Authoritatively approve or reject a pending mutation.
- **Request Body:**
  ```json
  {
    "approval_id": "appr-8821",
    "action": "APPROVE",
    "comment": "Verified against executive sales agreement"
  }
  ```
- **Response (`200 OK`):**
  ```json
  {
    "approval_id": "appr-8821",
    "status": "COMMITTED",
    "executed_at": "2026-11-21T09:18:22Z",
    "downstream_result": { "odata_status": 204 }
  }
  ```

---

## 3. Standalone Nexus-Bridge Service (FastAPI — Port 8090)

### `POST /ingest`
- **Purpose:** Chunk and index an incoming document into hybrid vector storage.
- **Request Body:**
  ```json
  {
    "tenant_id": "tenant-1",
    "source": "sharepoint",
    "record_id": "spo-file-991",
    "title": "Q3 Revenue Forecast.xlsx",
    "content": "Raw document text content...",
    "metadata": { "department": "Finance", "author": "Vijay Paliwal" }
  }
  ```
- **Response:** `{"status": "indexed", "chunks": 4, "vector_id": "v-spo-file-991"}`.

### `POST /search`
- **Purpose:** Perform hybrid dense + sparse retrieval with Reciprocal Rank Fusion.
- **Request Body:**
  ```json
  {
    "query": "brightline logistics lead status",
    "tenant_id": "tenant-1",
    "top_k": 5
  }
  ```
- **Response:** Returns scored source candidates ranked by RRF score ($k=60$).
