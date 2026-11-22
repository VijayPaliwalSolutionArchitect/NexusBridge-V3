# NexusBridge V3 — Documentation Index

> **System Owner:** Vijay Paliwal / SHIVAM ITCS  
> **Platform Version:** NexusBridge V3 Enterprise Dual-Runtime Platform  
> **Status:** Production-Ready & Tested (29/29 Green Unit/Integration Tests)  
> **Target Deployments:** Multi-Tenant Enterprise VPS / Azure Kubernetes / Docker Compose  

Welcome to the **NexusBridge V3** authoritative knowledge base. This directory contains complete architecture, API contracts, verification matrices, deployment runbooks, and design decisions for the NexusBridge V3 platform.

---

## Quick Start & Learning Path

| Document | Purpose & When to Read |
|---|---|
| [`../README.md`](../README.md) | 60-second executive summary, 5-band architecture, ports matrix, quickstart commands |
| [`OPERATIONS-HANDBOOK.md`](OPERATIONS-HANDBOOK.md) | **Complete Operations Handbook:** How to run, test, and verify that all systems are A-OK |
| [`CLI-AND-DEVELOPMENT-HANDBOOK.md`](CLI-AND-DEVELOPMENT-HANDBOOK.md) | **Master Terminal CLI Reference:** General shell commands, Python, .NET, Next.js, Git, Docker, and Database tooling |
| [`TROUBLESHOOTING-AND-TRIAGE-HANDBOOK.md`](TROUBLESHOOTING-AND-TRIAGE-HANDBOOK.md) | **Production Triage Manual:** File management, port conflicts, memory leaks, log forensics, and disaster recovery |
| [`CAPABILITIES-AND-FEATURES.md`](CAPABILITIES-AND-FEATURES.md) | **Feature Inventory & UI/UX Pro:** 5-band capabilities, guardrails, and Front-End design details |
| [`ROADMAP-AND-INTEGRATIONS.md`](ROADMAP-AND-INTEGRATIONS.md) | **Roadmap & Ecosystem:** Microsoft 365, Dataverse, Teams, OneNote, and autonomous intelligence |
| [`deployment/WINDOWS-11-SETUP.md`](deployment/WINDOWS-11-SETUP.md) | Getting NexusBridge V3 running on **Windows 11** (verified commands, Python 3.14 fixes, zero-credential simulation) |
| [`ONBOARDING-5DAY.md`](ONBOARDING-5DAY.md) | Day-by-day engineer onboarding path (from repo clone to deep internals) |
| [`QUESTIONARY.md`](QUESTIONARY.md) | 35-question comprehensive Q&A — system design review, client demo, and architect interview prep |

---

## Architecture & System Design

| Document | Purpose & Coverage |
|---|---|
| [`SYSTEM-ARCHITECTURE-AND-DIAGRAMS.md`](SYSTEM-ARCHITECTURE-AND-DIAGRAMS.md) | **Comprehensive Architectural Blueprint:** 5 bands, module connections, sequence lifecycles, 3 state machines, telemetry payloads, and modification guides |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | High-level 5-band architecture: Ingress edge, AI core, data spine, Next.js workspace |
| [`architecture/ARCHITECTURE.md`](architecture/ARCHITECTURE.md) | Deep component-wise architecture: .NET 8 Ingress, FastAPI core, FastMCP, Vectorstore |
| [`architecture/WRITE-GOVERNANCE.md`](architecture/WRITE-GOVERNANCE.md) | **The Core Security Path:** Human-in-the-loop write governance, before/after diffs, and Dataverse audit |
| [`FLOWCHARTS.md`](FLOWCHARTS.md) | Full-system + component-wise Mermaid diagrams (ingress, query flow, RRF, router, approvals) |
| [`rag/RAGFLOW-INFORMED-BUILD.md`](rag/RAGFLOW-INFORMED-BUILD.md) | Hybrid RAG architecture: bge-m3 dense + BM25 sparse + Reciprocal Rank Fusion ($k=60$) |
| [`help-docs/nexusbridge_v3_complete_system_architecture.md`](help-docs/nexusbridge_v3_complete_system_architecture.md) | Detailed operational architecture & verified test breakdown |
| [`SOURCE-BLUEPRINT.txt`](SOURCE-BLUEPRINT.txt) | Authoritative original system design blueprint |

---

## API & Integration Contracts

| Document | Purpose & Coverage |
|---|---|
| [`API.md`](API.md) | Complete REST endpoints, SSE copilot chat stream, FastMCP tool specs, and webhook payloads |

---

## Verification, Testing & QA

| Document | Purpose & Coverage |
|---|---|
| [`TESTING.md`](TESTING.md) | Testing philosophy, evals-gate suite layout, and Python 3.14 DirectClient test harness |
| [`EDGE-CASES.md`](EDGE-CASES.md) | Full 29-test matrix, edge cases (grounding refusals, budget caps, tenant isolation, concurrency) |
| [`runbooks/OPERATIONS.md`](runbooks/OPERATIONS.md) | Daily operational runbook, monitoring probes, budget reallocations, and n8n sync |
| [`runbooks/TROUBLESHOOTING.md`](runbooks/TROUBLESHOOTING.md) | Verified issue catalogue: root causes and resolutions across Windows 11, FastAPI, and .NET |

---

## Deployment & Production

| Document | Purpose & Coverage |
|---|---|
| [`deployment/WINDOWS-11-SETUP.md`](deployment/WINDOWS-11-SETUP.md) | Local developer environment setup on Windows 11 |
| [`deployment/VPS-DEPLOYMENT.md`](deployment/VPS-DEPLOYMENT.md) | Production Linux VPS deployment (Docker Compose, Caddy TLS, non-root UID 10001, backups) |
| [`../deploy/README.md`](../deploy/README.md) | Multi-stage Docker build specifications and container topology |

---

## Recommended Reading Order (New Engineer)

1. [`../README.md`](../README.md) — 60-second orientation
2. [`deployment/WINDOWS-11-SETUP.md`](deployment/WINDOWS-11-SETUP.md) — Setup local environment and verify all 29 tests pass
3. [`FLOWCHARTS.md`](FLOWCHARTS.md) — Visual walkthrough of system interactions
4. [`architecture/WRITE-GOVERNANCE.md`](architecture/WRITE-GOVERNANCE.md) — Understand the critical human-in-the-loop write path
5. [`rag/RAGFLOW-INFORMED-BUILD.md`](rag/RAGFLOW-INFORMED-BUILD.md) — Master the hybrid retrieval and fusion mechanics
6. [`EDGE-CASES.md`](EDGE-CASES.md) — Understand error boundaries and resilience safeguards
7. [`QUESTIONARY.md`](QUESTIONARY.md) — Deep conceptual Mastery for demos and architectural discussions
