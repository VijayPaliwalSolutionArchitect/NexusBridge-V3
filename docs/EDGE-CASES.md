# NexusBridge V3 — Test Cases & Edge Cases

> **Owner:** Vijay Paliwal / SHIVAM ITCS  
> **Status:** 29 Test Scenarios Verified (All PASS)  
> **Companion Documents:** `docs/TESTING.md`, `docs/runbooks/TROUBLESHOOTING.md`  

---

## 1. Verified Test Cases Matrix (29/29 Pass)

| # | Test Suite | Test Name | Scenario Tested | Result |
|---|---|---|---|---|
| 1 | API Smoke | `test_healthz_and_readyz_never_500` | Probes `/healthz` and `/readyz` | **PASS** |
| 2 | API Smoke | `test_copilot_chat_returns_sources_cost_trace` | Inspects chat payload structure | **PASS** |
| 3 | API Smoke | `test_documents_scoped_and_flagged` | Verifies department-scoped doc list | **PASS** |
| 4 | API Smoke | `test_saved_query_crud_roundtrip` | Saved query create, list, delete | **PASS** |
| 5 | API Smoke | `test_approvals_inbox_flow` | Lists pending mutation approvals | **PASS** |
| 6 | API Smoke | `test_admin_endpoints_deny_default_persona` | Validates 403 on unprivileged admin calls | **PASS** |
| 7 | Budget Router | `test_fallback_when_preferred_model_over_budget` | Trigger fallback when pool budget spent | **PASS** |
| 8 | Budget Router | `test_hard_cap_exhausts_pool_gracefully` | Graceful degradation on 100% quota | **PASS** |
| 9 | Budget Router | `test_admin_override_is_sanctioned_breach` | Admin override permitted with audit entry | **PASS** |
| 10 | Budget Router | `test_every_answer_carries_cost_and_traceable_spend` | Token and USD calculations verified | **PASS** |
| 11 | Budget Router | `test_set_budget_structural_replace` | Dynamic runtime budget configuration | **PASS** |
| 12 | Budget Router | `test_default_router_sim_mode_never_touches_network` | 100% offline simulation verified | **PASS** |
| 13 | Grounding | `test_every_claim_is_grounded[q3 revenue forecast]` | Citation attribution for financial query | **PASS** |
| 14 | Grounding | `test_every_claim_is_grounded[brightline logistics]` | Citation attribution for CRM query | **PASS** |
| 15 | Grounding | `test_every_claim_is_grounded[o365 adoption issues]` | Citation attribution for support query | **PASS** |
| 16 | Grounding | `test_grounding_helper_contract` | Verifies overlap math and threshold | **PASS** |
| 17 | Recall | `test_golden_query_recall[q3 revenue forecast]` | Validates SharePoint recall | **PASS** |
| 18 | Recall | `test_golden_query_recall[brightline logistics]` | Validates Dataverse recall | **PASS** |
| 19 | Recall | `test_golden_query_recall[o365 adoption issues]` | Validates cross-source recall | **PASS** |
| 20 | Recall | `test_sim_router_is_grounded_and_priced` | Simulated answer grounding & cost verify | **PASS** |
| 21 | Recall | `test_cross_source_synthesis` | SharePoint + Dataverse multi-hop fusion | **PASS** |
| 22 | Tenant Isolation | `test_same_query_two_tenants_disjoint_sources` | Proves disjoint result sets across tenants | **PASS** |
| 23 | Tenant Isolation | `test_tenant1_cannot_address_tenant2_corpus` | Negative test: Tenant 1 denied Tenant 2 docs | **PASS** |
| 24 | Tenant Isolation | `test_tenant2_cannot_address_tenant1_corpus` | Negative test: Tenant 2 denied Tenant 1 docs | **PASS** |
| 25 | Tenant Isolation | `test_vector_leg_namespacing_belt_and_braces` | Proves Qdrant collection isolation | **PASS** |
| 26 | Write Governance | `test_no_mutation_before_approval` | Zero database changes before approval | **PASS** |
| 27 | Write Governance | `test_deny_is_zero_mutation` | Denied approval makes zero changes | **PASS** |
| 28 | Write Governance | `test_approve_then_execute_mutates_once` | Approval executes exactly 1 write | **PASS** |
| 29 | Write Governance | `test_reader_persona_cannot_trigger_write` | Unauthorized user receives 403 Forbidden | **PASS** |

---

## 2. Critical Edge Cases Handled

### 1. Cross-Source Multi-Leg Synthesis
- **Edge Case:** Query mentions both a document and a CRM lead (`"brightline logistics lead status"`).
- **Failure Mode:** A naive query planner could classify the intent solely as "sharepoint" and discard Dataverse leads.
- **Resolution:** `services/nexus_bridge/query_planner.py` treats source hints as relevance boosts rather than strict exclusions, allowing both SharePoint document `d3` and Dataverse entity `lead-1` to be synthesized into the answer.

### 2. Zero-Hallucination Refusal ("No-Gift")
- **Edge Case:** User asks about an unindexed out-of-corpus topic (e.g., `"current weather in Paris"`).
- **Failure Mode:** Model hallucination or fabrication of plausible-sounding facts.
- **Resolution:** Candidate grounding score calculation evaluates token overlap against retrieved source passages. If score < `min_grounding_score` (0.15), the system declines to guess and returns a polite refusal message with zero citations.

### 3. Python 3.14 + Windows 11 anyio Threadpool Deadlock
- **Edge Case:** Running synchronous integration tests on Windows 11 with Python 3.14.
- **Failure Mode:** AnyIO's threadpool management hangs during Starlette `TestClient` context exit.
- **Resolution:** In-process `DirectClient` executes ASGI requests within monitored worker threads with deterministic timeouts, bypassing AnyIO threadpool deadlocks.

### 4. Concurrent Write Approvals
- **Edge Case:** Two approvers click "Approve" simultaneously on the same pending mutation.
- **Failure Mode:** Double-execution against the Dataverse API.
- **Resolution:** PostgreSQL row-level locks (`SELECT FOR UPDATE`) combined with status check `WHERE status = 'PENDING'` guarantee exactly one execution; the second request receives the existing committed state.
