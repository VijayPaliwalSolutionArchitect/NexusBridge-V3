# NexusBridge V3 — Day-to-Day Operations Runbook

> **Owner:** Vijay Paliwal / SHIVAM ITCS  
> **Audience:** DevOps Engineers, Platform Operators, and System Administrators  

---

## 1. Daily Health Checks & Monitoring

Perform the following daily verification checks to ensure platform stability:

### 1.1 Service Health Probes
```bash
# Band 1: Ingress Gateway
curl -s http://localhost:8085/health | jq .

# Band 3: FastAPI Core Engine
curl -s http://localhost:8000/healthz | jq .
curl -s http://localhost:8000/readyz | jq .

# Band 3: Nexus-Bridge RAG Service
curl -s http://localhost:8090/health | jq .

# Band 4: Redis Ping
docker compose exec redis redis-cli ping
```

---

## 2. Managing Tenant AI Budgets

When a customer requests budget adjustments or triggers spending warnings:

1. **Check Current Spend:**
   Query the budget ledger via the admin API or console (`/admin`):
   ```bash
   curl -H "Authorization: Bearer <admin-token>" \
     http://localhost:8000/v1/admin/tenants/tenant-1/budget
   ```

2. **Update Hard Spending Cap:**
   To increase a tenant's monthly spend limit from \$100 to \$250:
   ```bash
   curl -X POST -H "Authorization: Bearer <admin-token>" \
     -H "Content-Type: application/json" \
     -d '{"monthly_budget_usd": 250.00, "soft_warning_threshold": 0.80}' \
     http://localhost:8000/v1/admin/tenants/tenant-1/budget
   ```

3. **Emergency Override (Sanctioned Breach):**
   If a high-priority customer requires immediate critical reasoning during an exhausted budget, trigger an emergency override with an audit comment:
   ```bash
   curl -X POST -H "Authorization: Bearer <admin-token>" \
     -H "Content-Type: application/json" \
     -d '{"override_enabled": true, "reason": "Approved by CTO for annual investor meeting"}' \
     http://localhost:8000/v1/admin/tenants/tenant-1/override
   ```

---

## 3. Ingestion & Document Re-indexing

When SharePoint libraries or Dataverse entities are updated in bulk:

```bash
# Trigger re-indexing for a specific tenant
curl -X POST -H "Authorization: Bearer <admin-token>" \
  -H "Content-Type: application/json" \
  -d '{"tenant_id": "tenant-1", "source": "sharepoint", "full_refresh": false}' \
  http://localhost:8000/v1/admin/sync/trigger
```

---

## 4. Monitoring Write Approvals

Review pending and completed approvals:
- **Pending Approvals:** Navigate to `/approvals` in the web application or query `GET /v1/approvals?status=PENDING`.
- **Audit Logs:** All approved and denied mutations are logged in the PostgreSQL `approvals` table with immutable before/after snapshots and timestamp signatures.
