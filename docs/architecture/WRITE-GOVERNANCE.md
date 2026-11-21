# NexusBridge V3 — Write Governance & Mutation Ownership

> **Owner:** Vijay Paliwal / SHIVAM ITCS  
> **Security Classification:** Core Compliance Directive  
> **Status:** Enforced & Verified via `tests/test_write_confirmation.py`  

---

## 1. The Core Compliance Challenge

Enterprise customers distrust generative AI when it is granted unconstrained write access to core systems of record (Microsoft Dynamics 365, Dataverse, SharePoint, Salesforce). An errant LLM hallucination could overwrite revenue contracts, misqualify high-value sales leads, or delete critical case files.

**NexusBridge V3 solves this with strict Write Governance:**
> **Doctrine:** An LLM agent may propose mutations, but it can **NEVER** directly execute mutations against Dynamics 365 or SharePoint without affirmative human authorization.

---

## 2. Human-in-the-Loop Write Architecture

```mermaid
sequenceDiagram
    autonumber
    actor User as Copilot User
    participant Web as Web Client (Next.js)
    participant API as API Core (FastAPI)
    participant MCP as FastMCP Tool Server
    participant DB as Postgres (Approval Ledger)
    actor Approver as Dept Approver / Manager
    participant D365 as Dynamics 365 Dataverse

    User->>Web: "Update Lead Brightline status to Disqualified"
    Web->>API: POST /v1/copilot/chat
    API->>MCP: Call update_lead(id="lead-101", status="Disqualified")
    
    rect rgb(30, 40, 60)
        Note over MCP,DB: Deny-By-Default Interception
        MCP->>MCP: Check tool policy (MUTATION_REQUIRES_APPROVAL)
        MCP->>DB: INSERT INTO approvals (tenant_id, entity, before_state, after_state, status='PENDING')
        DB-->>MCP: approval_id = "appr-8821"
        MCP-->>API: Yield ApprovalIntent(id="appr-8821", diff={before, after})
    end

    API-->>Web: Reply: "Proposed lead update created. Awaiting approval."
    Note over Web: Approvals badge updates (1 pending)

    Approver->>Web: Navigate to /approvals
    Web->>Approver: Render visual before/after diff card
    Approver->>Web: Click "Approve"
    Web->>API: POST /v1/approvals/resolve { id: "appr-8821", action: "APPROVE" }
    
    rect rgb(20, 50, 30)
        Note over API,D365: Authoritative Execution
        API->>D365: PATCH /api/data/v9.2/leads(lead-101) [status: Disqualified, created_by: ai-nexusbridge]
        D365-->>API: 204 No Content
        API->>DB: UPDATE approvals SET status='COMMITTED', executed_at=NOW()
    end

    API-->>Web: 200 OK (Status: Committed)
    Web-->>Approver: Visual success confirmation
```

---

## 3. Four Golden Rules of Write Governance

1. **Zero Direct Mutation:** Tool calls with mutation semantics (`create_lead`, `update_lead`, `upsert_opportunity`, `delete_record`) never directly connect to the target database in the user turn. They emit an immutable `ApprovalIntent`.
2. **Visual Before/After Diffs:** Every approval item stores a serialized snapshot of the entity state before the proposed edit, and the exact delta after the edit. The UI renders this as a color-coded visual diff (green additions, red subtractions).
3. **Role-Based Authorization:**
   - Standard Copilot users (`persona="reader"` or `"sales"`) can only propose mutations.
   - Only department power users or administrators (`persona="manager"` or `"admin"`) possess the capability to resolve approvals.
   - Readers attempting to force an approval resolve receive an immediate `403 Forbidden`.
4. **Idempotent Execution & Tamper-Evident Audit:**
   - Approvals are assigned unique idempotency keys. Repeated approval clicks execute the downstream write **exactly once**.
   - If an approval is rejected (`action="DENY"`), zero mutations reach the external CRM, and the ledger records the denial reason.

---

## 4. Test Verification Matrix (`tests/test_write_confirmation.py`)

All 4 governance scenarios are verified automatically in the test suite:

| Test Case | Scenario Verified | Expected Outcome |
|---|---|---|
| `test_no_mutation_before_approval` | User issues an update lead request | `status="PENDING"`, target entity remains unchanged |
| `test_deny_is_zero_mutation` | Approver rejects proposed change | `status="DENIED"`, exactly zero CRM mutations committed |
| `test_approve_then_execute_mutates_once` | Approver accepts change; repeated calls made | Exactly 1 mutation committed; subsequent calls return cached result |
| `test_reader_persona_cannot_trigger_write` | Unauthorized user attempts to execute write | `403 Forbidden` returned; write execution blocked |
