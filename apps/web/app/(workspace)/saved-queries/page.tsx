"use client";
/*
 * app/(workspace)/saved-queries/page.tsx — F3: saved queries + scheduled digests.
 * Owner: SHIVAM ITCS · list, create and schedule recurring digests against
 * /v1/saved-queries. Local state drives the list; create/delete/update call the
 * API and reconcile the list on success (single source of truth is the backend).
 */
import * as React from "react";
import { api, ApiError } from "@/lib/api-client";
import type { SavedQuery } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input, Textarea } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Spinner } from "@/components/ui/spinner";

/** cron-ish simplicity: a friendly "every" bucket instead of raw cron. */
const SCHEDULES = [
  { value: "", label: "None (on-demand)" },
  { value: "daily@08:00", label: "Daily 08:00" },
  { value: "weekly@09:00", label: "Weekly Mon 09:00" },
  { value: "monthly@07:00", label: "Monthly 1st 07:00" },
];

export default function SavedQueriesPage() {
  const [items, setItems] = React.useState<SavedQuery[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const [createOpen, setCreateOpen] = React.useState(false);
  const [label, setLabel] = React.useState("");
  const [query, setQuery] = React.useState("");
  const [persona, setPersona] = React.useState("power-user");
  const [schedule, setSchedule] = React.useState("");
  const [enabled, setEnabled] = React.useState(true);
  const [saving, setSaving] = React.useState(false);

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(await api.listSaved());
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not load saved queries.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => { load(); }, [load]);

  const create = async () => {
    if (!label.trim() || !query.trim()) return;
    setSaving(true);
    setError(null);
    try {
      await api.createSaved({ label: label.trim(), query: query.trim(), persona, schedule, enabled });
      setCreateOpen(false);
      setLabel(""); setQuery(""); setSchedule(""); setEnabled(true);
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not save query.");
    } finally {
      setSaving(false);
    }
  };

  const toggle = async (id: string, curr: boolean) => {
    const item = items.find((i) => i.id === id);
    if (!item) return;
    setError(null);
    try {
      await api.updateSaved(id, {
        label: item.label, query: item.query, persona: item.persona,
        schedule: item.schedule, enabled: !curr,
      });
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not update query.");
    }
  };

  const remove = async (id: string) => {
    setError(null);
    try {
      await api.deleteSaved(id);
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not delete query.");
    }
  };

  return (
    <div className="space-y-5">
      <header className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-fg-strong">Saved queries &amp; digests</h1>
          <p className="text-sm text-fg-muted">Reusable Copilot prompts and scheduled summary digests</p>
        </div>
        <Button onClick={() => setCreateOpen(true)}>+ New query</Button>
      </header>

      {error && <p className="text-xs text-danger">{error}</p>}

      {loading ? (
        <div className="flex items-center gap-2 text-fg-muted"><Spinner size={16} /> Loading…</div>
      ) : items.length === 0 ? (
        <p className="text-sm text-fg-muted">No saved queries yet. Create your first reusable prompt above.</p>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          {items.map((it) => (
            <Card key={it.id}>
              <CardHeader className="flex flex-row items-start justify-between gap-2">
                <CardTitle className="text-sm flex items-center gap-2">
                  {it.label}
                  <Badge tone={it.schedule ? "info" : "neutral"}>
                    {it.schedule ? "digest" : "query"}
                  </Badge>
                </CardTitle>
                <Switch
                  checked={it.enabled ?? true}
                  onCheckedChange={() => toggle(it.id, it.enabled ?? true)}
                  aria-label={`Enable ${it.label}`}
                />
              </CardHeader>
              <CardContent className="flex flex-col gap-2">
                <p className="text-sm text-fg-muted">{it.query}</p>
                <div className="flex items-center justify-between text-[11px] text-fg-muted">
                  <span>{it.schedule || "on-demand"}</span>
                  {it.last_run_at && <span>last run · {new Date(it.last_run_at).toLocaleString()}</span>}
                </div>
                <div className="flex justify-end">
                  <Button variant="ghost" size="sm" className="text-danger" onClick={() => remove(it.id)}>
                    Delete
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* create dialog */}
      <Dialog
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="New saved query / digest"
        footer={
          <>
            <Button variant="outline" onClick={() => setCreateOpen(false)}>Cancel</Button>
            <Button onClick={create} disabled={saving || !label.trim() || !query.trim()}>
              {saving ? <Spinner size={14} /> : "Save"}
            </Button>
          </>
        }
      >
        <div className="flex flex-col gap-3">
          <label className="flex flex-col gap-1 text-xs text-fg-muted">
            Label
            <Input value={label} onChange={(e) => setLabel(e.target.value)} placeholder="e.g. Weekly churn digest" />
          </label>
          <label className="flex flex-col gap-1 text-xs text-fg-muted">
            Prompt
            <Textarea value={query} onChange={(e) => setQuery(e.target.value)} placeholder="e.g. Summarise which customers churned last week and why" />
          </label>
          <div className="grid grid-cols-2 gap-3">
            <label className="flex flex-col gap-1 text-xs text-fg-muted">
              Persona
              <Select value={persona} onChange={(e) => setPersona(e.target.value)}>
                <option value="power-user">power-user</option>
                <option value="analyst">analyst</option>
                <option value="executive">executive</option>
              </Select>
            </label>
            <label className="flex flex-col gap-1 text-xs text-fg-muted">
              Schedule
              <Select value={schedule} onChange={(e) => setSchedule(e.target.value)}>
                {SCHEDULES.map((s) => <option key={s.value || "none"} value={s.value}>{s.label}</option>)}
              </Select>
            </label>
          </div>
        </div>
      </Dialog>
    </div>
  );
}
