"use client";
/*
 * app/(workspace)/approvals/diff.tsx — full before/after diff dialog.
 * Owner: SHIVAM ITCS · renders every changed field of a write-request as a
 * side-by-side old → new comparison with subtle cross-out/green highlights,
 * so approvers never have to trust the summary line. Read-only by design: the
 * decision buttons live on the card, keeping this modal purely observational.
 */
import * as React from "react";
import type { Approval, ApprovalDiff } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";

export function DiffDialog({
  approval, onClose,
}: { approval: Approval | null; onClose: () => void }) {
  if (!approval) return null;

  const fields = Object.entries(approval.diff ?? {});

  return (
    <Dialog
      open={!!approval}
      onClose={onClose}
      title={
        <span className="flex items-center gap-2">
          Field diff · {approval.tool} / {approval.table}
          <Badge tone={approval.status === "pending" ? "warn" : "neutral"}>{approval.status}</Badge>
        </span>
      }
      footer={
        <Button variant="outline" onClick={onClose}>Close</Button>
      }
    >
      <div className="space-y-2">
        <p className="text-xs text-fg-muted">
          Record <span className="font-mono text-fg-strong">{approval.record_id}</span> · requested by{" "}
          <span className="text-fg-strong">{approval.actor}</span> ({approval.actor_persona})
        </p>
        {approval.rationale && (
          <p className="rounded border border-border bg-surface2 p-2 text-xs text-fg-muted">
            {approval.rationale}
          </p>
        )}

        {fields.length === 0 ? (
          <p className="text-sm text-fg-muted">No field changes were recorded for this request.</p>
        ) : (
          <div className="space-y-2 overflow-y-auto" style={{ maxHeight: "45vh" }}>
            {fields.map(([k, v]) => (
              <div key={k} className="rounded border border-border text-xs">
                <div className="border-b border-border bg-surface2 px-3 py-1.5 font-mono text-fg-strong">{k}</div>
                <div className="grid grid-cols-2 divide-x divide-border">
                  <div className="p-2.5">
                    <div className="mb-1 text-[10px] uppercase tracking-wide text-fg-muted">Before</div>
                    <span className="line-through decoration-danger/80">{stringify(v?.before)}</span>
                  </div>
                  <div className="p-2.5">
                    <div className="mb-1 text-[10px] uppercase tracking-wide text-fg-muted">After</div>
                    <span className="font-medium text-ok">{stringify(v?.after)}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </Dialog>
  );
}

/** Render scalar/object change values defensively. */
function stringify(x: unknown): string {
  if (x === undefined || x === null) return "∅ (unset)";
  if (typeof x === "object") return JSON.stringify(x, null, 0);
  return String(x);
}
