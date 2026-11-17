"use client";
/*
 * app/(workspace)/governance/page.tsx — F5: dept power-user governance console.
 * Owner: SHIVAM ITCS · lets a department power-user (not a SHIVAM sysadmin)
 * tune their piece of the guardrails: which write tools are armed per role,
 * which data scopes each role may ground on, the approval threshold (USD) and
 * the auto-approve switch, plus an audit export. Reads + PUTs /v1/governance
 * and POSTs /v1/governance/audit/export.
 *
 * The governance object uses the compact map shapes the backend returns
 * (write_tools_per_role / scopes_per_role → role → tool/scope names). The UI
 * flattens those maps into editable role × tool tables, then saves back the
 * same map shape — a "dirty write" followed by a reconcile to the server's copy.
 */
import * as React from "react";
import { api, ApiError } from "@/lib/api-client";
import type { Governance } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Spinner } from "@/components/ui/spinner";

export default function GovernancePage() {
  const [gov, setGov] = React.useState<Governance | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [saving, setSaving] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [exporting, setExporting] = React.useState(false);

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setGov(await api.getGovernance());
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not load governance settings.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => { load(); }, [load]);

  if (loading) {
    return <div className="flex items-center gap-2 text-fg-muted"><Spinner size={16} /> Loading…</div>;
  }
  if (!gov) {
    return <p className="text-sm text-danger">{error || "Governance unavailable."}</p>;
  }

  // Immutable-style draft edits: clone the map so React sees a new reference.
  const setTools = (fn: (m: Record<string, string[]>) => Record<string, string[]>) =>
    setGov((prev) => (prev ? { ...prev, write_tools_per_role: fn(prev.write_tools_per_role) } : prev));

  const setScopes = (fn: (m: Record<string, string[]>) => Record<string, string[]>) =>
    setGov((prev) => (prev ? { ...prev, scopes_per_role: fn(prev.scopes_per_role) } : prev));

  const save = async () => {
    setSaving(true);
    setError(null);
    try {
      const updated = await api.putGovernance(gov);
      setGov(updated); // reconcile to the server's canonical copy
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not save governance settings.");
    } finally {
      setSaving(false);
    }
  };

  const exportAudit = async () => {
    setExporting(true);
    setError(null);
    try {
      const res = await api.exportAudit();
      // The API returns a structured AuditExport JSON object — download it.
      const blob = new Blob([JSON.stringify(res, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `nexusbridge-audit-${res.tenant_id}.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Audit export failed.");
    } finally {
      setExporting(false);
    }
  };

  const roles = Array.from(new Set([
    ...Object.keys(gov.write_tools_per_role),
    ...Object.keys(gov.scopes_per_role),
  ]));
  const tools = Array.from(new Set(Object.values(gov.write_tools_per_role).flat()));
  const allScopes = Array.from(new Set(Object.values(gov.scopes_per_role).flat()));

  return (
    <div className="space-y-6">
      <header className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-fg-strong">Department governance</h1>
          <p className="text-sm text-fg-muted">Power-user guardrails for scopes, write tools and approval policy</p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" onClick={exportAudit} disabled={exporting}>
            {exporting ? <Spinner size={14} /> : "Export audit"}
          </Button>
          <Button onClick={save} disabled={saving}>
            {saving ? <Spinner size={14} /> : "Save changes"}
          </Button>
        </div>
      </header>

      {error && <p className="text-xs text-danger">{error}</p>}

      {/* Write-tool permissions per role */}
      <Card>
        <CardHeader>
          <CardTitle>Write-tool permissions</CardTitle>
          <CardDescription>Which mutation tools each role may invoke</CardDescription>
        </CardHeader>
        <CardContent>
          <RoleMatrix
            roles={roles}
            columns={tools}
            checked={(r, c) => (gov.write_tools_per_role[r] || []).includes(c)}
            onToggle={(r, c, on) =>
              setTools((m) => {
                const cur = new Set(m[r] || []);
                if (on) cur.add(c); else cur.delete(c);
                return { ...m, [r]: Array.from(cur) };
              })
            }
            empty="No write tools configured."
          />
        </CardContent>
      </Card>

      {/* Scopes per role */}
      <Card>
        <CardHeader>
          <CardTitle>Data scopes</CardTitle>
          <CardDescription>Which data silos each role&apos;s Copilot may ground on</CardDescription>
        </CardHeader>
        <CardContent>
          <RoleMatrix
            roles={roles}
            columns={allScopes}
            checked={(r, c) => (gov.scopes_per_role[r] || []).includes(c)}
            onToggle={(r, c, on) =>
              setScopes((m) => {
                const cur = new Set(m[r] || []);
                if (on) cur.add(c); else cur.delete(c);
                return { ...m, [r]: Array.from(cur) };
              })
            }
            empty="No scopes configured."
          />
        </CardContent>
      </Card>

      {/* Approval policy */}
      <Card>
        <CardHeader>
          <CardTitle>Approval policy</CardTitle>
          <CardDescription>Financial threshold and auto-approve behaviour</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <label className="flex flex-col gap-1.5 text-xs text-fg-muted">
            Approval threshold (USD)
            <span className="text-[10px]">Writes of &gt; this value require human approval</span>
            <Input
              type="number"
              step="0.01"
              min="0"
              value={gov.approval_threshold_usd}
              onChange={(e) =>
                setGov((prev) => prev ? { ...prev, approval_threshold_usd: Number(e.target.value) || 0 } : prev)
              }
            />
          </label>

          <div className="flex items-start gap-3 rounded border border-border bg-surface2 p-3">
            <Switch
              checked={gov.auto_approve}
              onCheckedChange={(v) => setGov((prev) => prev ? { ...prev, auto_approve: v } : prev)}
              aria-label="Auto-approve low-risk writes"
            />
            <div>
              <p className="text-sm text-fg-strong">Auto-approve low-risk writes</p>
              <p className="text-xs text-fg-muted">
                Below-threshold mutations skip the review queue but stay auditable
              </p>
            </div>
          </div>

          <div className="sm:col-span-2 flex items-center justify-between rounded border border-border px-4 py-3">
            <div>
              <p className="text-sm text-fg-strong">Audit export</p>
              <p className="text-xs text-fg-muted">
                {gov.audit_export_enabled ? "Enabled" : "Disabled"} · pending approvals must be resolved first
              </p>
            </div>
            <Badge tone={gov.audit_export_enabled ? "ok" : "neutral"}>
              {gov.audit_export_enabled ? "on" : "off"}
            </Badge>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

/** A role × column permission matrix rendered as toggle cells. */
function RoleMatrix({ roles, columns, checked, onToggle, empty }: {
  roles: string[];
  columns: string[];
  checked: (role: string, col: string) => boolean;
  onToggle: (role: string, col: string, on: boolean) => void;
  empty: string;
}) {
  if (columns.length === 0) {
    return <p className="text-sm text-fg-muted">{empty}</p>;
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border text-left text-xs text-fg-muted">
            <th className="py-2 pr-4 font-medium">Role</th>
            {columns.map((c) => (
              <th key={c} className="px-2 py-2 text-center font-medium">{c}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {roles.map((role) => (
            <tr key={role} className="border-b border-border/60">
              <td className="py-2 pr-4 font-medium text-fg-strong">{role}</td>
              {columns.map((c) => (
                <td key={c} className="px-2 py-2 text-center">
                  <div className="flex justify-center">
                    <Switch
                      checked={checked(role, c)}
                      onCheckedChange={(on) => onToggle(role, c, on)}
                      aria-label={`${role} ${c}`}
                    />
                  </div>
                </td>
              ))}
            </tr>
          ))}
          {roles.length === 0 && (
            <tr><td className="py-2 text-fg-muted">No roles defined.</td></tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
