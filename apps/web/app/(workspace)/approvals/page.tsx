"use client";
/*
 * app/(workspace)/approvals/page.tsx — F4: governed write approvals.
 * Owner: SHIVAM ITCS · lists pending/approved/denied write-requests with a
 * before → after diff view and approve/reject actions against /v1/approvals.
 * A filter tab bar keeps the three states scannable, matching the router's
 * `?status=` query. Approve/deny optimistically update then reconcile the list.
 */
import * as React from "react";
import { api, ApiError } from "@/lib/api-client";
import type { Approval, ApprovalDiff } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Spinner } from "@/components/ui/spinner";
import { Tabs } from "@/components/ui/tabs";
import { DiffDialog } from "./diff";

type Filter = "pending" | "approved" | "denied" | "all";

const FILTERS: Record<Filter, string> = {
  pending: "pending",
  approved: "approved",
  denied: "denied",
  all: "all",
};

export default function ApprovalsPage() {
  const [filter, setFilter] = React.useState<Filter>("pending");
  const [items, setItems] = React.useState<Approval[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [busyId, setBusyId] = React.useState<string | null>(null);
  const [diffTarget, setDiffTarget] = React.useState<Approval | null>(null);

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const status = filter === "all" ? null : (filter as "pending" | "approved" | "denied");
      setItems(await api.listApprovals(status));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not load approvals.");
    } finally {
      setLoading(false);
    }
  }, [filter]);

  React.useEffect(() => { load(); }, [load]);

  const decide = async (a: Approval, action: "approve" | "deny") => {
    setBusyId(a.approval_id);
    setError(null);
    try {
      await (action === "approve" ? api.approve(a.approval_id) : api.deny(a.approval_id));
      // Reconcile: reload the list so the row reflects its transitioned status.
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Approval action failed.");
    } finally {
      setBusyId(null);
    }
  };

  const tabView = (
    <TabPanel
      items={items}
      loading={loading}
      error={error}
      busyId={busyId}
      onDecide={decide}
      onShowDiff={setDiffTarget}
    />
  );

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-lg font-semibold text-fg-strong">Write approvals</h1>
        <p className="text-sm text-fg-muted">
          Human-in-the-loop control for Copilot-initiated record mutations
        </p>
      </header>

      <Tabs
        value={filter}
        onValueChange={(v) => setFilter(v as Filter)}
        tabs={[
          { value: "pending", label: "Pending", content: tabView },
          { value: "approved", label: "Approved", content: tabView },
          { value: "denied", label: "Denied", content: tabView },
          { value: "all", label: "All", content: tabView },
        ]}
      />

      <DiffDialog
        approval={diffTarget}
        onClose={() => setDiffTarget(null)}
      />
    </div>
  );
}

function TabPanel({
  items, loading, error, busyId, onDecide, onShowDiff,
}: {
  items: Approval[];
  loading: boolean;
  error: string | null;
  busyId: string | null;
  onDecide: (a: Approval, action: "approve" | "deny") => void;
  onShowDiff: (a: Approval) => void;
}) {
  if (loading) {
    return <div className="flex items-center gap-2 text-fg-muted"><Spinner size={16} /> Loading…</div>;
  }
  if (error) return <p className="text-xs text-danger">{error}</p>;
  if (items.length === 0) {
    return <p className="text-sm text-fg-muted">No approvals in this state.</p>;
  }
  return (
    <div className="grid gap-3">
      {items.map((a) => (
        <Card key={a.approval_id}>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <CardTitle className="text-sm">{a.tool} · {a.table}</CardTitle>
                <StatusBadge status={a.status} />
              </div>
              <span className="font-mono text-xs text-fg-muted">{a.record_id}</span>
            </div>
            <CardDescription>
              requested by <span className="text-fg-strong">{a.actor}</span> ({a.actor_persona}) ·{" "}
              {new Date(a.created_at).toLocaleString()}
              {a.decided_by && <> · decided by {a.decided_by}</>}
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            <p className="text-xs text-fg-muted">{a.rationale || "No rationale provided."}</p>
            <DiffPreview diff={a.diff} />
            {a.status === "pending" && (
              <div className="flex justify-end gap-2 pt-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={busyId === a.approval_id}
                  onClick={() => onShowDiff(a)}
                >
                  View full diff
                </Button>
                <Button
                  variant="danger"
                  size="sm"
                  disabled={busyId === a.approval_id}
                  onClick={() => onDecide(a, "deny")}
                >
                  Deny
                </Button>
                <Button
                  size="sm"
                  disabled={busyId === a.approval_id}
                  onClick={() => onDecide(a, "approve")}
                >
                  {busyId === a.approval_id ? <Spinner size={12} /> : "Approve"}
                </Button>
              </div>
            )}
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

function StatusBadge({ status }: { status: Approval["status"] }) {
  const tone =
    status === "approved" ? "ok" : status === "denied" ? "danger" : status === "expired" ? "neutral" : "warn";
  return <Badge tone={tone}>{status}</Badge>;
}

/** Compact table rows of changed fields (shown collapsed on the card). */
function DiffPreview({ diff }: { diff: ApprovalDiff }) {
  const fields = Object.entries(diff ?? {}).slice(0, 3);
  if (fields.length === 0) return null;
  return (
    <div className="overflow-hidden rounded border border-border text-xs">
      {fields.map(([k, v], i) => {
        const before = v?.before;
        const after = v?.after;
        return (
          <div key={k} className={`grid grid-cols-[110px_1fr_1fr] items-start gap-2 p-2 ${i > 0 ? "border-t border-border" : ""}`}>
            <span className="font-mono text-fg-muted">{k}</span>
            <span className="line-through decoration-danger/70">{String(before ?? "∅")}</span>
            <span className="text-ok">{String(after ?? "∅")}</span>
          </div>
        );
      })}
      {Object.keys(diff).length > 3 && (
        <div className="border-t border-border p-2 text-fg-muted">
          + {Object.keys(diff).length - 3} more fields
        </div>
      )}
    </div>
  );
}


