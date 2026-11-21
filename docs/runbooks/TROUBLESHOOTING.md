# NexusBridge V3 — Troubleshooting Guide & Issue Catalogue

> **Owner:** Vijay Paliwal / SHIVAM ITCS  
> **Status:** All Documented Issues Verified & Resolved in Production  

---

## 1. Python 3.14 + FastAPI Pydantic V1 Deprecation Error

### Symptoms:
```
fastapi.exceptions.FastAPIError: Invalid args for response field!
Hint: check that Request is a valid Pydantic field type.
```

### Root Cause:
In Python 3.14, typing annotations with `request: Request | None = None` inside FastAPI dependency functions cause Pydantic to attempt schema generation for `Request`, which fails on Python 3.14's strict type inspection.

### Resolution:
Declare `request: Request` directly without default `None`. FastAPI injects the active ASGI request object automatically.

```python
# Fixed in services/api/app/auth.py
async def get_current_user(
    request: Request,
    authorization: str | None = Header(default=None),
) -> SessionContext:
    ...
```

---

## 2. Python 3.14 Windows 11 anyio Threadpool Deadlock

### Symptoms:
Pytest hangs indefinitely on Windows 11 when running synchronous tests against FastAPI using Starlette's `TestClient`.

### Root Cause:
Starlette's `TestClient` uses AnyIO's `BlockingPortal` and `anyio.to_thread.run_sync`. On Windows 11 with Python 3.14, the Windows IOCP Proactor event loop fails to signal thread completion back to the synchronous caller during thread termination.

### Resolution:
Implemented **`DirectClient`** in `tests/conftest.py`. It wraps an in-process `httpx.BaseTransport` that directly formats ASGI scopes and runs the request loop in a dedicated worker thread with a 3.0-second timeout guard.

---

## 3. Cross-Source Multi-Leg Synthesis Filter Exclusion

### Symptoms:
Golden query `"brightline logistics lead status"` only returned SharePoint document `d3`, failing to retrieve Dataverse entity `lead-1`.

### Root Cause:
`services/nexus_bridge/query_planner.py` applied rigid exclusive filtering when source hints were detected, dropping Dataverse legs when the word "status" or "logistics" matched document keyword lists.

### Resolution:
Modified `query_planner.py` so that source hints act as **relevance boosts** in Reciprocal Rank Fusion rather than hard exclusionary filters. Both SharePoint files and Dataverse CRM leads are recalled and synthesized together.

---

## 4. BudgetLedger Test Disconnection

### Symptoms:
`AssertionError: assert 0.0 == 1.0` in `test_budget_router.py`.

### Root Cause:
`BudgetLedger.within_budget` and `snapshot()` checked internal default registries rather than the dynamic mock registries passed by the test cases.

### Resolution:
Updated `services/ai_router/engine.py` to accept and reference the active registry instance, ensuring that mock budget modifications immediately reflect in ledger queries.

---

## 5. Next.js Hydration Warning on Dynamic Themes

### Symptoms:
`Warning: Extra attributes from the server: class, style` on Next.js initial render.

### Root Cause:
Browser extensions injecting dark mode or theme attributes before React mounts.

### Resolution:
Added `suppressHydrationWarning` to `<html lang="en">` in `apps/web/app/layout.tsx`.
