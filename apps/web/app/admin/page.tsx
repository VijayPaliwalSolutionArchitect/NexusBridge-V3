"use client";
/*
 * app/admin/page.tsx — SHIVAM Admin Console (sysadmin persona only).
 * Owner: SHIVAM ITCS · all administrative surfaces in one screen behind tabs:
 *   – Tenants & app registrations
 *   – Connectors & scope
 *   – LLM registry (order + budgets)
 *   – Index sync status
 *   – Trace explorer
 *   – Permission model matrix
 *   – Usage / cost report (CSS bar chart — no heavy chart lib)
 * Every tab is backed by a typed api-client call and renders REAL seeded data
 * from the backend. Costs/tokens/latency come straight from the /v1/admin/*
 * payloads; charts are pure-CSS divs sized by value so `npm run build` needs
 * zero extra chart dependencies.
 */
import * as React from "react";
import { api, ApiError } from "@/lib/api-client";
import type {
  AppRegistration, ApprovalConfig, Connector, IndexStatus, LlmModel, LlmRegistry,
  PermissionsMatrix, Tenant, UsageAggregate,
} from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";
import { Switch } from "@/components/ui/switch";
import { Tabs } from "@/components/ui/tabs";
import { fmtUsd, fmtNum, fmtMs } from "@/lib/format";

export default function AdminPage() {
  const [error, setError] = React.useState<string | null>(null);

  return (
    <div className="space-y-5">
      <header className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-fg-strong">SHIVAM Admin Console</h1>
          <p className="text-sm text-fg-muted">Sysadmin · cross-tenant, registry, sync, trace &amp; cost control</p>
        </div>
        <Badge tone="info">sysadmin</Badge>
      </header>

      {error && <p className="text-xs text-danger">{error}</p>}

      <Tabs
        value="tenants"
        tabs={[
          { value: "tenants", label: "Tenants & Apps", content: <TenantsTab onError={setError} /> },
          { value: "connectors", label: "Connectors", content: <ConnectorsTab onError={setError} /> },
          { value: "llm", label: "LLM Registry", content: <LlmTab onError={setError} /> },
          { value: "index", label: "Index Sync", content: <IndexTab onError={setError} /> },
          { value: "traces", label: "Trace Explorer", content: <TracesTab onError={setError} /> },
          { value: "permissions", label: "Permissions", content: <PermissionsTab onError={setError} /> },
          { value: "usage", label: "Usage & Cost", content: <UsageTab onError={setError} /> },
        ]}
      />
    </div>
  );
}

/* --------------------------- Tenants & Apps ------------------------------ */

function TenantsTab({ onError }: TabProps) {
  const [tenants, setTenants] = React.useState<Tenant[]>([]);
  const [selected, setSelected] = React.useState<string | null>(null);
  const [apps, setApps] = React.useState<AppRegistration[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [name, setName] = React.useState("");
  const [domain, setDomain] = React.useState("");
  const [entra, setEntra] = React.useState("");

  React.useEffect(() => {
    (async () => {
      try {
        setTenants(await api.listTenants());
      } catch (e) { onError(msg(e)); }
      finally { setLoading(false); }
    })();
  }, [onError]);

  React.useEffect(() => {
    if (!selected) { setApps([]); return; }
    setLoading(true);
    api.listApps(selected).then(setApps).catch((e) => onError(msg(e))).finally(() => setLoading(false));
  }, [selected, onError]);

  const create = async () => {
    if (!name.trim() || !domain.trim()) return;
    try {
      const t = await api.createTenant({ name: name.trim(), domain: domain.trim(), ms_entra_tenant_id: entra.trim() || "00000000-0000-0000-0000-000000000000" });
      setTenants((p) => [...p, t]);
      setName(""); setDomain(""); setEntra("");
    } catch (e) { onError(msg(e)); }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Tenants &amp; app registrations</CardTitle>
        <CardDescription>Each M365/D365 tenant and its registered SSO apps</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4 lg:grid-cols-2">
        <div>
          <div className="space-y-2">
            {tenants.map((t) => (
              <button
                key={t.id}
                onClick={() => setSelected(t.id)}
                className={`flex w-full items-center justify-between rounded border px-3 py-2 text-left hover:border-brand/50 ${selected === t.id ? "border-brand/60 bg-surface2" : "border-border"}`}
              >
                <span>
                  <span className="block text-sm text-fg-strong">{t.name}</span>
                  <span className="block text-xs text-fg-muted">{t.domain} · {t.id}</span>
                </span>
                <span className="font-mono text-[10px] text-fg-muted">{t.ms_entra_tenant_id}</span>
              </button>
            ))}
            {tenants.length === 0 && !loading && <p className="text-sm text-fg-muted">No tenants yet.</p>}
          </div>

          <div className="mt-4 grid grid-cols-1 gap-2">
            <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Tenant name" />
            <Input value={domain} onChange={(e) => setDomain(e.target.value)} placeholder="domain.com" />
            <Input value={entra} onChange={(e) => setEntra(e.target.value)} placeholder="MS Entra tenant id (optional)" />
            <Button onClick={create} disabled={!name.trim() || !domain.trim()}>+ Create tenant</Button>
          </div>
        </div>

        <div>
          <h3 className="mb-2 text-sm font-medium text-fg-strong">App registrations</h3>
          {selected ? (
            <div className="space-y-2">
              {apps.map((a) => (
                <div key={a.id} className="flex items-center justify-between rounded border border-border px-3 py-2">
                  <div>
                    <p className="text-sm text-fg-strong">{a.app_name}</p>
                    <p className="font-mono text-[11px] text-fg-muted">{a.client_id}</p>
                    <p className="text-[11px] text-fg-muted">{a.allowed_scopes.join(", ")}</p>
                  </div>
                  <Badge tone={a.enabled ? "ok" : "neutral"}>{a.enabled ? "enabled" : "disabled"}</Badge>
                </div>
              ))}
              {apps.length === 0 && !loading && <p className="text-sm text-fg-muted">No apps for this tenant.</p>}
            </div>
          ) : (
            <p className="text-sm text-fg-muted">Select a tenant to see its app registrations.</p>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

/* ------------------------------- Connectors ------------------------------ */

function ConnectorsTab({ onError }: TabProps) {
  const [rows, setRows] = React.useState<Connector[]>([]);
  const [loading, setLoading] = React.useState(true);

  React.useEffect(() => {
    api.listConnectors().then(setRows).catch((e) => onError(msg(e))).finally(() => setLoading(false));
  }, [onError]);

  const toggle = async (c: Connector) => {
    try {
      const updated = await api.updateConnector(c.id, { enabled: !c.enabled });
      setRows((p) => p.map((x) => (x.id === c.id ? updated : x)));
    } catch (e) { onError(msg(e)); }
  };

  if (loading) return <Loader />;
  return (
    <Card>
      <CardHeader>
        <CardTitle>Connectors &amp; scope</CardTitle>
        <CardDescription>Ingestion drivers, their scopes and sync health</CardDescription>
      </CardHeader>
      <CardContent>
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border text-left text-xs text-fg-muted">
              <th className="py-2 pr-3">Connector</th>
              <th className="py-2 pr-3">Driver</th>
              <th className="py-2 pr-3">Scopes</th>
              <th className="py-2 pr-3">Status</th>
              <th className="py-2 pr-3">Last sync</th>
              <th className="py-2 text-right">Enabled</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.id} className="border-b border-border/60">
                <td className="py-2 pr-3 font-medium text-fg-strong">{c.source}</td>
                <td className="py-2 pr-3 font-mono text-xs text-fg-muted">{c.driver}</td>
                <td className="py-2 pr-3 text-xs text-fg-muted">{c.scopes.join(", ") || "–"}</td>
                <td className="py-2 pr-3"><Badge tone={c.status === "healthy" ? "ok" : c.status === "error" ? "danger" : "warn"}>{c.status || "unknown"}</Badge></td>
                <td className="py-2 pr-3 text-xs text-fg-muted">{c.last_sync_at ? new Date(c.last_sync_at).toLocaleString() : "never"}</td>
                <td className="py-2 text-right">
                  <div className="flex justify-end"><Switch checked={c.enabled} onCheckedChange={() => toggle(c)} aria-label={`Enable ${c.source}`} /></div>
                </td>
              </tr>
            ))}
            {rows.length === 0 && <tr><td colSpan={6} className="py-3 text-fg-muted">No connectors.</td></tr>}
          </tbody>
        </table>
      </CardContent>
    </Card>
  );
}

/* ------------------------------- LLM Registry ---------------------------- */

function LlmTab({ onError }: TabProps) {
  const [reg, setReg] = React.useState<LlmRegistry | null>(null);
  const [saving, setSaving] = React.useState(false);

  React.useEffect(() => {
    api.getLlmRegistry().then(setReg).catch((e) => onError(msg(e)));
  }, [onError]);

  const move = (id: string, dir: -1 | 1) => {
    if (!reg) return;
    const idx = reg.pools[0]?.models.indexOf(id);
    if (idx === undefined || idx < 0) return;
    const to = idx + dir;
    const models = [...reg.pools[0].models];
    if (to < 0 || to >= models.length) return;
    [models[idx], models[to]] = [models[to], models[idx]];
    setReg({ ...reg, pools: [{ ...reg.pools[0], models }] });
  };

  const setBudget = (id: string, v: number) => {
    if (!reg) return;
    const models = reg.models.map((m) => (m.id === id ? { ...m, monthly_budget_cap_usd: v } : m));
    setReg({ ...reg, models });
  };

  const save = async () => {
    if (!reg) return;
    setSaving(true);
    try {
      const order = reg.pools[0]?.models;
      const budgets: Record<string, number> = {};
      for (const m of reg.models) if (m.monthly_budget_cap_usd) budgets[m.id] = m.monthly_budget_cap_usd;
      await api.putLlmRegistry({ order, budgets });
    } catch (e) { onError(msg(e)); }
    finally { setSaving(false); }
  };

  if (!reg) return <Loader />;
  const pool = reg.pools[0];

  return (
    <div className="space-y-4">
      <div className="flex justify-end">
        <Button onClick={save} disabled={saving}>{saving ? <Spinner size={14} /> : "Save registry"}</Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Pool &quot;{pool?.name}&quot;</CardTitle>
          <CardDescription>Up/down reorders primary→fallback routing</CardDescription>
        </CardHeader>
        <CardContent className="space-y-2">
          {pool?.models.map((id, i) => (
            <div key={id} className="flex items-center justify-between rounded border border-border px-3 py-2">
              <span className="font-mono text-sm text-fg-strong">#{i + 1} · {id}</span>
              <div className="flex gap-1">
                <Button size="sm" variant="outline" disabled={i === 0} onClick={() => move(id, -1)}>↑</Button>
                <Button size="sm" variant="outline" disabled={i === (pool.models.length - 1)} onClick={() => move(id, 1)}>↓</Button>
              </div>
            </div>
          ))}
        </CardContent>
      </Card>

      <div className="grid gap-3 md:grid-cols-3">
        {reg.models.map((m) => (
          <Card key={m.id}>
            <CardHeader>
              <CardTitle className="text-sm font-mono">{m.name}</CardTitle>
              <CardDescription>{m.kind} · {fmtUsd(m.cost_per_1k_in)}/1k in · {fmtUsd(m.cost_per_1k_out)}/1k out{m.override(m)}</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-2">
              <BudgetInput label="Monthly budget cap (USD)" value={m.monthly_budget_cap_usd ?? 0} onChange={(v) => setBudget(m.id, v)} />
              {m.hard_cap_usd != null && (
                <p className="text-[11px] text-fg-muted">Hard cap: {fmtUsd(m.hard_cap_usd)}</p>
              )}
              {m.fallback && <p className="text-[11px] text-fg-muted">Fallback: {m.fallback}</p>}
            </CardContent>
          </Card>
        ))}
      </div>
      {reg.simulate && <p className="text-xs text-warn">Registry running in SIMULATE mode — no external calls.</p>}
    </div>
  );
}
// helper to show admin override marker
function override(m: LlmModel) { return m.admin_override ? " · ⚑ override" : ""; }

/* ------------------------------ Index Sync ------------------------------- */

function IndexTab({ onError }: TabProps) {
  const [data, setData] = React.useState<{ tenant_id: string; connectors: IndexStatus[]; simulate: boolean } | null>(null);

  React.useEffect(() => {
    api.getIndexStatus().then(setData).catch((e) => onError(msg(e)));
  }, [onError]);

  if (!data) return <Loader />;
  const totalDocs = data.connectors.reduce((s, c) => s + c.doc_count, 0);
  const totalChunks = data.connectors.reduce((s, c) => s + c.chunk_count, 0);

  return (
    <div className="space-y-4">
      <div className="grid gap-3 md:grid-cols-3">
        <Metric label="Documents" value={fmtNum(totalDocs)} />
        <Metric label="Chunks" value={fmtNum(totalChunks)} />
        <Metric label="Max freshness" value={fmtMs(Math.max(...data.connectors.map((c) => c.freshness_s), 0) * 1000, 1)} />
      </div>
      <Card>
        <CardContent className="space-y-3">
          {data.connectors.map((c) => {
            const freshness = c.freshness_s > 0;
            return (
              <div key={c.id} className="flex items-center justify-between rounded border border-border px-3 py-2">
                <div>
                  <p className="text-sm font-medium text-fg-strong">{c.source}</p>
                  <p className="text-xs text-fg-muted">{c.embedding_backend || "embedding"} · {c.id}</p>
                </div>
                <div className="text-right text-xs text-fg-muted">
                  <p>{fmtNum(c.doc_count)} docs · {fmtNum(c.chunk_count)} chunks</p>
                  <p>{freshness ? `synced ${fmtMs(c.freshness_s * 1000, 1)} ago` : "not indexed"}</p>
                </div>
              </div>
            );
          })}
          {data.connectors.length === 0 && <p className="text-sm text-fg-muted">No index sync state.</p>}
        </CardContent>
      </Card>
      {data.simulate && <p className="text-xs text-warn">Index status simulated — no real vector store connected.</p>}
    </div>
  );
}

/* ---------------------------- Trace Explorer ----------------------------- */

function TracesTab({ onError }: TabProps) {
  const [rows, setRows] = React.useState<any[]>([]);
  const [anomalyOnly, setAnomalyOnly] = React.useState(false);
  const [loading, setLoading] = React.useState(true);

  React.useEffect(() => {
    setLoading(true);
    api.listTraces(anomalyOnly).then(setRows).catch((e) => onError(msg(e))).finally(() => setLoading(false));
  }, [anomalyOnly, onError]);

  if (loading) return <Loader />;
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <div>
            <CardTitle>Trace explorer</CardTitle>
            <CardDescription>Per-request pipeline traces for a run</CardDescription>
          </div>
          <div className="flex items-center gap-2 text-xs text-fg-muted">
            <Switch checked={anomalyOnly} onCheckedChange={setAnomalyOnly} aria-label="Anomalies only" />
            Anomalies only
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border text-left text-xs text-fg-muted">
              <th className="py-2 pr-3">Trace</th>
              <th className="py-2 pr-3">Model</th>
              <th className="py-2 pr-3">Tokens</th>
              <th className="py-2 pr-3">Cost</th>
              <th className="py-2 pr-3">Latency</th>
              <th className="py-2 pr-3">Status</th>
              <th className="py-2">&#9203; at</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((t, i) => (
              <tr key={t.trace_id || i} className="border-b border-border/60">
                <td className="py-2 pr-3 font-mono text-xs text-fg-strong">{t.trace_id || t.id}</td>
                <td className="py-2 pr-3 text-xs text-fg-muted">{t.model}</td>
                <td className="py-2 pr-3 text-xs">{fmtNum(t.tokens ?? t.total_tokens ?? 0)}</td>
                <td className="py-2 pr-3 text-xs">{fmtUsd(t.cost_usd ?? 0)}</td>
                <td className="py-2 pr-3 text-xs">{fmtMs(t.latency_ms ?? t.duration_ms ?? 0)}</td>
                <td className="py-2 pr-3">
                  <Badge tone={t.anomaly ? "danger" : t.status === "error" ? "danger" : "ok"}>
                    {t.anomaly ? "anomaly" : t.status || "ok"}
                  </Badge>
                </td>
                <td className="py-2 text-xs text-fg-muted">{t.at ? new Date(t.at).toLocaleTimeString() : "–"}</td>
              </tr>
            ))}
            {rows.length === 0 && <tr><td colSpan={7} className="py-3 text-fg-muted">No traces recorded.</td></tr>}
          </tbody>
        </table>
      </CardContent>
    </Card>
  );
}

/* -------------------------- Permission model ------------------------------ */

function PermissionsTab({ onError }: TabProps) {
  const [data, setData] = React.useState<PermissionsMatrix | null>(null);

  React.useEffect(() => {
    api.getPermissions().then(setData).catch((e) => onError(msg(e)));
  }, [onError]);

  if (!data) return <Loader />;
  const roles = data.rows.map((r) => r.role);
  const allScopes = Array.from(new Set(data.rows.flatMap((r) => r.scopes)));
  const allTools = Array.from(new Set(data.rows.flatMap((r) => r.write_tools)));

  return (
    <div className="space-y-4">
      <PermissionsCard title="Scopes per role" rows={data.rows} roles={roles} cols={allScopes}
        has={(r, c) => r.scopes.includes(c)} />
      <PermissionsCard title="Write tools per role" rows={data.rows} roles={roles} cols={allTools}
        has={(r, c) => r.write_tools.includes(c)} />
      <Card>
        <CardHeader><CardTitle>Approvers</CardTitle></CardHeader>
        <CardContent>
          <table className="w-full text-sm">
            <tbody>
              {data.rows.map((r) => (
                <tr key={r.role} className="border-b border-border/60">
                  <td className="py-2 pr-4 font-medium text-fg-strong">{r.role}</td>
                  <td className="py-2 text-xs text-fg-muted">{r.approver || "–"}</td>
                  <td className="py-2 text-xs text-fg-muted">{r.groups?.join(", ") || ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}

function PermissionsCard({ title, rows, roles, cols, has }: {
  title: string; rows: PermissionsMatrix["rows"]; roles: string[]; cols: string[]; has: (r: any, c: string) => boolean;
}) {
  return (
    <Card>
      <CardHeader><CardTitle>{title}</CardTitle></CardHeader>
      <CardContent className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border text-left text-xs text-fg-muted">
              <th className="py-2 pr-4 font-medium">Role</th>
              {cols.map((c) => <th key={c} className="px-2 py-2 text-center font-medium">{c}</th>)}
            </tr>
          </thead>
          <tbody>
            {roles.map((role) => {
              const row = rows.find((r) => r.role === role)!;
              return (
                <tr key={role} className="border-b border-border/60">
                  <td className="py-2 pr-4 font-medium text-fg-strong">{role}</td>
                  {cols.map((c) => (
                    <td key={c} className="px-2 py-2 text-center">{has(row, c) ? <Dot ok /> : <Dot />}</td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </CardContent>
    </Card>
  );
}

function Dot({ ok }: { ok?: boolean }) {
  return <span className={`inline-block h-2.5 w-2.5 rounded-full ${ok ? "bg-ok" : "bg-border"}`} />;
}

/* ------------------------------ Usage & Cost ------------------------------ */

function UsageTab({ onError }: TabProps) {
  const [data, setData] = React.useState<UsageAggregate | null>(null);

  React.useEffect(() => {
    api.getUsage(30).then(setData).catch((e) => onError(msg(e)));
  }, [onError]);

  if (!data) return <Loader />;
  const entries = Object.entries(data.by_model || {}).sort((a, b) => b[1].cost_usd - a[1].cost_usd);
  const maxCost = Math.max(0.0001, ...entries.map(([, v]) => v.cost_usd));

  return (
    <div className="space-y-4">
      <div className="grid gap-3 md:grid-cols-3">
        <Metric label="Total cost (30d)" value={fmtUsd(data.total_cost_usd)} />
        <Metric label="Requests" value={fmtNum(data.requests)} />
        <Metric label="Models used" value={fmtNum(entries.length)} />
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Cost by model</CardTitle>
          <CardDescription>CSS bar chart — no heavy dependency</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {entries.map(([model, v]) => (
            <div key={model}>
              <div className="mb-1 flex justify-between text-xs">
                <span className="font-mono text-fg-strong">{model}</span>
                <span className="text-fg-muted">{fmtUsd(v.cost_usd)} · {fmtNum(v.requests)} req · {fmtNum(v.tokens)} tok</span>
              </div>
              <div className="h-3 w-full overflow-hidden rounded bg-surface2">
                <div className="h-full rounded bg-brand" style={{ width: `${Math.max(2, (v.cost_usd / maxCost) * 100)}%` }} />
              </div>
            </div>
          ))}
          {entries.length === 0 && <p className="text-sm text-fg-muted">No usage recorded in this period.</p>}
        </CardContent>
      </Card>
    </div>
  );
}

/* ------------------------------ Shared bits ------------------------------- */

type TabProps = { onError: (s: string) => void };

function Loader() {
  return <div className="flex items-center gap-2 text-fg-muted"><Spinner size={16} /> Loading…</div>;
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <Card>
      <CardContent className="p-4">
        <p className="text-xs text-fg-muted">{label}</p>
        <p className="mt-1 text-2xl font-semibold text-fg-strong">{value}</p>
      </CardContent>
    </Card>
  );
}

function BudgetInput({ label, value, onChange }: {
  label: string; value: number; onChange: (v: number) => void;
}) {
  return (
    <label className="flex flex-col gap-1 text-xs text-fg-muted">
      {label}
      <Input type="number" min={0} step="0.01" value={value} onChange={(e) => onChange(Number(e.target.value) || 0)} />
    </label>
  );
}

function msg(e: unknown): string {
  return e instanceof ApiError ? e.message : e instanceof Error ? e.message : "Request failed.";
}
