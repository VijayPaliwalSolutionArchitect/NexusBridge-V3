"use client";

import * as React from "react";
import type { Approval, ApprovalDiff } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { ShieldCheck, GitBranch, ArrowRight, User } from "lucide-react";

export function DiffDialog({
  approval,
  onClose,
}: {
  approval: Approval | null;
  onClose: () => void;
}) {
  if (!approval) return null;

  const fields = Object.entries(approval.diff ?? {});

  return (
    <Dialog
      open={!!approval}
      onClose={onClose}
      title={
        <div className="flex items-center gap-2.5">
          <GitBranch className="w-5 h-5 text-cyan-400" />
          <span className="font-bold text-fg-strong">
            Field Diff Inspector: {approval.tool} / {approval.table}
          </span>
          <span className={`px-2 py-0.5 rounded-full text-[10px] font-mono font-bold ${
            approval.status === "pending"
              ? "bg-amber-500/15 text-amber-300 border border-amber-500/30"
              : approval.status === "approved"
              ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
              : "bg-rose-500/15 text-rose-300 border border-rose-500/30"
          }`}>
            {approval.status.toUpperCase()}
          </span>
        </div>
      }
      footer={
        <Button variant="outline" onClick={onClose} className="rounded-xl border-border">
          Close Inspector
        </Button>
      }
    >
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between text-xs text-fg-muted pb-3 border-b border-border/60">
          <span>
            Record ID: <strong className="font-mono text-cyan-400">{approval.record_id}</strong>
          </span>
          <span className="flex items-center gap-1">
            <User className="w-3.5 h-3.5 text-blue-400" />
            Actor: <strong className="text-fg-strong">{approval.actor}</strong> ({approval.actor_persona})
          </span>
        </div>

        {approval.rationale && (
          <div className="rounded-xl border border-border/70 bg-surface3/70 p-3 text-xs text-fg-muted italic">
            &ldquo;{approval.rationale}&rdquo;
          </div>
        )}

        {fields.length === 0 ? (
          <p className="text-sm text-fg-muted py-4 text-center">
            No field mutations were recorded for this request.
          </p>
        ) : (
          <div className="space-y-3 overflow-y-auto max-h-[50vh] pr-1">
            {fields.map(([k, v]) => (
              <div key={k} className="rounded-xl border border-border/70 overflow-hidden text-xs font-mono">
                <div className="border-b border-border/60 bg-surface3 px-3 py-1.5 font-bold text-fg-strong flex items-center justify-between">
                  <span>Field: {k}</span>
                  <span className="text-[10px] text-cyan-400">Changed</span>
                </div>
                <div className="grid grid-cols-2 divide-x divide-border/60">
                  <div className="p-3 bg-rose-500/5">
                    <span className="block text-[10px] uppercase font-bold text-rose-400 mb-1">
                      Before (Current)
                    </span>
                    <span className="text-rose-300 line-through break-all text-xs">
                      {stringify(v?.before)}
                    </span>
                  </div>
                  <div className="p-3 bg-emerald-500/5">
                    <span className="block text-[10px] uppercase font-bold text-emerald-400 mb-1">
                      After (Proposed)
                    </span>
                    <span className="text-emerald-300 font-bold break-all text-xs">
                      {stringify(v?.after)}
                    </span>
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

function stringify(x: unknown): string {
  if (x === undefined || x === null) return "∅ (unset)";
  if (typeof x === "object") return JSON.stringify(x, null, 2);
  return String(x);
}
