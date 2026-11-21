"use client";

import * as React from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  ShieldCheck,
  CheckCircle2,
  XCircle,
  AlertCircle,
  Eye,
  Clock,
  User,
  GitBranch,
  Layers,
  ArrowRight,
  Filter,
} from "lucide-react";
import { api, ApiError } from "@/lib/api-client";
import type { Approval, ApprovalDiff } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import { DiffDialog } from "./diff";

type FilterType = "pending" | "approved" | "denied" | "all";

export default function ApprovalsPage() {
  const [filter, setFilter] = React.useState<FilterType>("pending");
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

  React.useEffect(() => {
    load();
  }, [load]);

  const decide = async (a: Approval, action: "approve" | "deny") => {
    setBusyId(a.approval_id);
    setError(null);
    try {
      await (action === "approve" ? api.approve(a.approval_id) : api.deny(a.approval_id));
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Approval action failed.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      {/* Header */}
      <header className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-border/60">
        <div>
          <h1 className="text-xl font-bold text-fg-strong flex items-center gap-2.5">
            <ShieldCheck className="w-6 h-6 text-emerald-400" />
            Human-in-the-Loop Write Governance
          </h1>
          <p className="text-sm text-fg-muted mt-0.5">
            Affirmative human verification for Copilot-initiated Dynamics 365 Dataverse &amp; SharePoint mutations
          </p>
        </div>

        {/* Tab Filters */}
        <div className="flex items-center gap-1.5 rounded-xl border border-border/80 bg-surface2/60 p-1 backdrop-blur-md">
          {(["pending", "approved", "denied", "all"] as FilterType[]).map((tab) => (
            <button
              key={tab}
              onClick={() => setFilter(tab)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold uppercase tracking-wider transition-all ${
                filter === tab
                  ? "bg-blue-600 text-white shadow-sm shadow-blue-500/20"
                  : "text-fg-muted hover:text-white hover:bg-surface3/60"
              }`}
            >
              {tab}
            </button>
          ))}
        </div>
      </header>

      {/* Main Approval Grid */}
      <div className="space-y-4">
        {loading ? (
          <div className="flex items-center justify-center py-16 gap-3 text-fg-muted">
            <Spinner size={20} />
            <span className="text-sm font-medium">Reconciling approval ledger...</span>
          </div>
        ) : error ? (
          <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-rose-300 text-sm flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        ) : items.length === 0 ? (
          <div className="rounded-2xl border border-border/70 bg-surface2/40 p-12 text-center">
            <CheckCircle2 className="w-10 h-10 text-emerald-400/60 mx-auto mb-3" />
            <h3 className="text-base font-bold text-fg-strong">Approval Queue Clean</h3>
            <p className="text-xs text-fg-muted mt-1">
              Zero mutations currently require attention in the &ldquo;{filter}&rdquo; state.
            </p>
          </div>
        ) : (
          <div className="grid gap-4">
            <AnimatePresence>
              {items.map((a) => (
                <motion.div
                  key={a.approval_id}
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, scale: 0.98 }}
                  className="rounded-2xl border border-border/80 bg-surface2/70 p-5 backdrop-blur-xl shadow-md hover:border-blue-500/30 transition-all space-y-4"
                >
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-border/50">
                    <div className="flex items-center gap-3">
                      <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-500/15 text-cyan-400 border border-blue-500/30">
                        <GitBranch className="w-4 h-4" />
                      </div>
                      <div>
                        <div className="flex items-center gap-2 font-bold text-fg-strong text-sm">
                          <span>{a.tool}</span>
                          <span className="text-border">/</span>
                          <span className="text-cyan-400 font-mono">{a.table}</span>
                        </div>
                        <p className="text-xs text-fg-muted mt-0.5">
                          Target Record: <span className="font-mono text-fg-strong">{a.record_id}</span>
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      <span className={`px-2.5 py-1 rounded-full text-xs font-mono font-semibold ${
                        a.status === "pending"
                          ? "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                          : a.status === "approved"
                          ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                          : "bg-rose-500/15 text-rose-300 border border-rose-500/30"
                      }`}>
                        {a.status.toUpperCase()}
                      </span>
                    </div>
                  </div>

                  {/* Metadata and Rationale */}
                  <div className="text-xs text-fg-muted flex flex-wrap items-center gap-4">
                    <span className="flex items-center gap-1.5">
                      <User className="w-3.5 h-3.5 text-blue-400" />
                      Requested by <strong className="text-fg-strong ml-0.5">{a.actor}</strong> ({a.actor_persona})
                    </span>
                    <span className="flex items-center gap-1.5 font-mono">
                      <Clock className="w-3.5 h-3.5 text-cyan-400" />
                      {new Date(a.created_at).toLocaleString()}
                    </span>
                    {a.decided_by && (
                      <span className="text-emerald-400 font-medium">
                        Decided by {a.decided_by}
                      </span>
                    )}
                  </div>

                  {a.rationale && (
                    <div className="rounded-xl bg-surface3/60 p-3 text-xs text-fg-muted border border-border/50 italic">
                      &ldquo;{a.rationale}&rdquo;
                    </div>
                  )}

                  {/* Diff Preview */}
                  <DiffPreview diff={a.diff} />

                  {/* Action Buttons */}
                  <div className="flex items-center justify-between pt-2 border-t border-border/50">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => setDiffTarget(a)}
                      className="border-border text-fg-muted hover:text-white text-xs font-medium flex items-center gap-1.5"
                    >
                      <Eye className="w-3.5 h-3.5" /> Full Diff Inspector
                    </Button>

                    {a.status === "pending" && (
                      <div className="flex items-center gap-2">
                        <Button
                          variant="danger"
                          size="sm"
                          disabled={busyId === a.approval_id}
                          onClick={() => decide(a, "deny")}
                          className="bg-rose-600/20 hover:bg-rose-600 text-rose-300 hover:text-white border border-rose-500/30 text-xs px-3"
                        >
                          <XCircle className="w-3.5 h-3.5 mr-1" /> Deny
                        </Button>
                        <Button
                          size="sm"
                          disabled={busyId === a.approval_id}
                          onClick={() => decide(a, "approve")}
                          className="bg-emerald-600 hover:bg-emerald-500 text-white text-xs px-4 shadow-sm shadow-emerald-600/30"
                        >
                          {busyId === a.approval_id ? (
                            <Spinner size={12} />
                          ) : (
                            <>
                              <CheckCircle2 className="w-3.5 h-3.5 mr-1" /> Authorize &amp; Commit
                            </>
                          )}
                        </Button>
                      </div>
                    )}
                  </div>
                </motion.div>
              ))}
            </AnimatePresence>
          </div>
        )}
      </div>

      <DiffDialog approval={diffTarget} onClose={() => setDiffTarget(null)} />
    </div>
  );
}

function DiffPreview({ diff }: { diff: ApprovalDiff }) {
  const fields = Object.entries(diff ?? {}).slice(0, 3);
  if (fields.length === 0) return null;

  return (
    <div className="rounded-xl border border-border/70 overflow-hidden font-mono text-xs">
      <div className="bg-surface3/80 px-3 py-1.5 text-[10px] uppercase font-bold text-fg-muted border-b border-border/60">
        Proposed Delta Snapshot
      </div>
      <div className="divide-y divide-border/50">
        {fields.map(([k, v]) => (
          <div key={k} className="grid grid-cols-1 sm:grid-cols-[140px_1fr_1fr] items-center gap-2 p-2.5 bg-surface2/40">
            <span className="font-semibold text-fg-strong">{k}</span>
            <span className="text-rose-400 line-through text-[11px] bg-rose-500/10 px-2 py-0.5 rounded border border-rose-500/20 truncate">
              {String(v?.before ?? "∅")}
            </span>
            <span className="text-emerald-400 font-bold text-[11px] bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20 truncate">
              {String(v?.after ?? "∅")}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
