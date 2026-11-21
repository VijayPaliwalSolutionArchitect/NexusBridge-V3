# NexusBridge V3 — Testing Philosophy & Verification Suite

> **Owner:** Vijay Paliwal / SHIVAM ITCS  
> **Suite Status:** 29/29 Unit & Integration Tests Passing (100% Green in ~1.5s)  
> **Execution Command:** `python -m pytest tests -v`  

---

## 1. Testing Philosophy

NexusBridge V3 adheres to a strict **Zero-Surprise Evals-Gate Doctrine**:
1. **Deterministic Local Simulation:** All tests execute with zero external credentials, zero internet access, and zero billable API calls. Golden seeded datasets simulate real M365 and D365 multi-tenant workloads.
2. **Sub-2-Second Verification:** The entire suite of 29 tests completes in ~1.5 seconds. Fast test execution ensures developer velocity and enables continuous pre-commit verification.
3. **Multi-Domain Coverage:** Testing covers the six critical enterprise vectors:
   - **Smoke & API Availability:** Guarantees routes never return unhandled 500s.
   - **Retrieval Recall:** Validates high precision and recall on golden cross-source queries.
   - **Citation Grounding:** Enforces strict provenance and prevents hallucinated claims.
   - **Budget Router & Hard Caps:** Proves spending limits and fallback mechanics.
   - **Multi-Tenant Isolation:** Proves complete data isolation across distinct tenant IDs.
   - **Write Governance:** Proves mutations cannot execute without affirmative human authorization.

---

## 2. Python 3.14 DirectClient Test Architecture

On Windows 11 with Python 3.14.0, asynchronous Starlette `TestClient` and `anyio.to_thread` threadpools can encounter internal IOCP event loop deadlocks during synchronous test runs.

To ensure instant and 100% reliable execution, NexusBridge V3 implements the **`DirectClient`** test harness in `tests/conftest.py`:
- Employs an in-process `httpx.BaseTransport` that directly formats ASGI HTTP scopes.
- Executes ASGI request loops in isolated, monitored worker threads with deterministic timeouts.
- Completely eliminates socket binding overhead, port collisions, and OS thread deadlocks.

---

## 3. Test Suite Breakdown

### 3.1 API Smoke Tests (`tests/test_api_smoke.py`)
- `test_healthz_and_readyz_never_500`: Proves `/healthz` and `/readyz` always respond with 200 OK.
- `test_copilot_chat_returns_sources_cost_trace`: Validates chat responses include source cards, cost ledgers, and trace IDs.
- `test_documents_scoped_and_flagged`: Validates document listings are strictly scoped to user departments.
- `test_saved_query_crud_roundtrip`: Verifies CRUD lifecycle for saved queries and daily digest subscriptions.
- `test_approvals_inbox_flow`: Verifies approval lifecycle from listing to resolution.
- `test_admin_endpoints_deny_default_persona`: Enforces that non-admin personas receive `403 Forbidden` on `/admin` routes.

### 3.2 AI Budget Router Tests (`tests/test_budget_router.py`)
- `test_fallback_when_preferred_model_over_budget`: Verifies automatic fallback to next pool when primary pool exceeds budget.
- `test_hard_cap_exhausts_pool_gracefully`: Verifies graceful degradation when monthly hard cap is exhausted.
- `test_admin_override_is_sanctioned_breach`: Validates admin emergency override capability.
- `test_every_answer_carries_cost_and_traceable_spend`: Guarantees token counting and USD spend on every response.
- `test_set_budget_structural_replace`: Tests programmatic runtime updates to tenant budget configurations.
- `test_default_router_sim_mode_never_touches_network`: Proves simulation mode executes completely offline.

### 3.3 Citation Grounding Tests (`tests/test_citation_grounding.py`)
- `test_every_claim_is_grounded[q3 revenue forecast]`: Verifies financial forecast claims cite SharePoint documents.
- `test_every_claim_is_grounded[brightline logistics lead status]`: Verifies lead status claims cite Dataverse entity records.
- `test_every_claim_is_grounded[o365 adoption issues]`: Verifies IT support claims cite Exchange/M365 incident docs.
- `test_grounding_helper_contract`: Tests the mathematical grounding score contract.

### 3.4 Retrieval Recall Tests (`tests/test_retrieval_recall.py`)
- Golden query recall tests for `q3 revenue forecast`, `brightline logistics lead status`, and `o365 adoption issues`.
- `test_sim_router_is_grounded_and_priced`: Confirms simulated model outputs adhere to strict pricing tiers.
- `test_cross_source_synthesis`: Proves single-query synthesis across both SharePoint files and Dataverse tables.

### 3.5 Multi-Tenant Isolation Tests (`tests/test_tenant_isolation.py`)
- `test_same_query_two_tenants_disjoint_sources`: Proves identical queries by Tenant 1 and Tenant 2 return strictly disjoint source cards.
- `test_tenant1_cannot_address_tenant2_corpus`: Proves Tenant 1 cannot access Tenant 2 documents.
- `test_tenant2_cannot_address_tenant1_corpus`: Proves Tenant 2 cannot access Tenant 1 documents.
- `test_vector_leg_namespacing_belt_and_braces`: Proves vector collection hashing guarantees physical partition separation.

### 3.6 Write Confirmation Tests (`tests/test_write_confirmation.py`)
- `test_no_mutation_before_approval`: Validates target CRM entity remains unchanged prior to approval.
- `test_deny_is_zero_mutation`: Confirms rejection results in zero database mutations.
- `test_approve_then_execute_mutates_once`: Verifies idempotent execution upon approval.
- `test_reader_persona_cannot_trigger_write`: Enforces authorization barriers against unauthorized roles.
