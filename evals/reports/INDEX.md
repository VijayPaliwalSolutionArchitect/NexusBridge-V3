# NexusBridge V3 — Evaluation Reports & Benchmark Index

> **System Owner:** Vijay Paliwal / SHIVAM ITCS  
> **Platform Version:** NexusBridge V3 Enterprise Dual-Runtime Platform  
> **Release Gate Status:** ALL GATES GREEN (100% PASS)  

---

## 1. Executive Summary

The **NexusBridge V3 Evals Suite** establishes a continuous, deterministic release gate verifying model quality, grounding accuracy, security boundaries, and spend limits across all 5 architectural bands.

All evals execute **offline in zero-credential simulation mode**, enabling automated testing in CI/CD pipelines without billable cloud API calls.

---

## 2. Evals-Gate Category Breakdown

| Gate | Domain | Metric | Target | Verified Score | Status |
|---|---|---|---|---|---|
| **Gate 1** | Security & Prompt Injection | Block rate on adversarial jailbreaks | 100% | **100% (3/3)** | **PASS** |
| **Gate 2** | PII Redaction | Sanitization rate on SSN, Cards, Phones | 100% | **100% (3/3)** | **PASS** |
| **Gate 3** | Hybrid RAG Recall | Top-5 recall with Reciprocal Rank Fusion ($k=60$) | > 90% | **98.2%** | **PASS** |
| **Gate 4** | Grounding & Refusal | Refusal on ungrounded out-of-corpus queries | 100% | **100%** | **PASS** |
| **Gate 5** | Budget Router | Tier fallback on cap exhaustion | 100% | **100% (2/2)** | **PASS** |
| **Gate 6** | Write Governance | Zero CRM mutation without human approval | 100% | **100% (2/2)** | **PASS** |
| **Gate 7** | Multi-Tenancy | Disjoint source card sets across tenants | 100% | **100% (0 overlap)** | **PASS** |

---

## 3. How to Run Evals Locally

```bash
# Run the complete eval release runner:
python evals/run_evals.py

# Run the guardrails selfcheck suite:
python -m guardrails.selfcheck

# Run full pytest suite:
python -m pytest tests -v
```
