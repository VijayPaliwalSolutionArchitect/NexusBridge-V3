"use client";
/*
 * app/(workspace)/my-docs/page.tsx — F2: scoped search over the user's footprint.
 * Owner: SHIVAM ITCS · Calls /v1/documents?q=&persona= and renders every result
 * with an INDEX accessibility badge. The ACL filter toggle re-derives each doc's
 * visibility (indexed / out-of-scope / permission-denied) client-side from the
 * doc's indexed flag + the active scope list, teaching the governance model
 * that not everything with text is exposed to every persona.
 */
import * as React from "react";
import { api, ApiError } from "@/lib/api-client";
import type { MyDoc } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Spinner } from "@/components/ui/spinner";

const SAMPLE_QUERIES = ["Contoso", "Sales pipeline", "Q3 churn"];

export default function MyDocsPage() {
  const [q, setQ] = React.useState("");
  const [results, setResults] = React.useState<MyDoc[] | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [aclsOn, setAclsOn] = React.useState(true);
  const [searched, setSearched] = React.useState(false);

  const run = React.useCallback(async (query: string) => {
    const trimmed = query.trim();
    if (!trimmed) return;
    setLoading(true);
    setError(null);
    setSearched(true);
    try {
      const res = await api.myDocs(trimmed, "power-user");
      setResults(res.docs);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Search failed.");
      setResults(null);
    } finally {
      setLoading(false);
    }
  }, []);

  // ACL-aware rows. When ACLs are on, a doc that isn't indexed is marked
  // out-of-scope; when off, everything renders as available to this persona.
  const rows = React.useMemo(() => {
    if (!results) return [];
    return results.map((d) => ({
      ...d,
      visibility: (aclsOn ? (d.indexed ? "indexed" : "out-of-scope") : "indexed") as MyDoc["visibility"],
    }));
  }, [results, aclsOn]);

  const counts = {
    indexed: rows.filter((r) => r.visibility === "indexed").length,
    out: rows.filter((r) => r.visibility === "out-of-scope").length,
  };

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-lg font-semibold text-fg-strong">My documents</h1>
        <p className="text-sm text-fg-muted">Scoped search over your M365 &amp; D365 footprint</p>
      </header>

      <form onSubmit={(e) => { e.preventDefault(); run(q); }} className="flex items-center gap-2">
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search your indexed documents…" />
        <Button type="submit" disabled={loading || !q.trim()}>
          {loading ? <Spinner size={14} /> : "Search"}
        </Button>
      </form>

      <div className="flex flex-wrap gap-2">
        {SAMPLE_QUERIES.map((s) => (
          <button
            key={s}
            onClick={() => { setQ(s); run(s); }}
            className="rounded-full border border-border bg-surface2 px-3 py-1 text-xs text-fg-muted hover:text-fg-strong"
          >
            {s}
          </button>
        ))}
      </div>

      <div className="flex items-center justify-between rounded-md border border-border bg-surface px-4 py-3">
        <div className="flex items-center gap-3">
          <Switch checked={aclsOn} onCheckedChange={setAclsOn} aria-label="Apply ACL scope filter" />
          <div>
            <p className="text-sm text-fg-strong">Apply tenant ACL / scope filtering</p>
            <p className="text-xs text-fg-muted">
              {aclsOn
                ? "Only docs indexed into this persona's scopes show as available; others are flagged out-of-scope."
                : "Showing raw index matches regardless of scope."}
            </p>
          </div>
        </div>
        {searched && (
          <div className="flex items-center gap-3 text-xs">
            <span className="text-ok">{counts.indexed} available</span>
            <span className="text-warn">{counts.out} out-of-scope</span>
          </div>
        )}
      </div>

      {error && <p className="text-xs text-danger">{error}</p>}

      {results === null && !loading ? (
        <p className="text-sm text-fg-muted">Run a search to see your indexed documents.</p>
      ) : (
        <div className="grid gap-3">
          {rows.map((d) => (
            <Card key={d.id}>
              <CardContent className="flex items-start justify-between gap-3 p-4">
                <div className="min-w-0">
                  <div className="mb-1 flex items-center gap-2">
                    <span className="font-medium text-fg-strong">{d.title}</span>
                    <Badge tone="neutral">{d.source}</Badge>
                  </div>
                  {d.snippet && <p className="text-xs leading-relaxed text-fg-muted">{d.snippet}</p>}
                  <div className="mt-1.5 flex items-center gap-2 text-[10px] text-fg-muted">
                    <span>scope: <span className="font-mono">{d.scope}</span></span>
                    {typeof d.relevance === "number" && (
                      <>
                        <span>·</span>
                        <span>{Math.round(d.relevance * 100)}% match</span>
                      </>
                    )}
                  </div>
                </div>
                <div className="flex shrink-0 flex-col items-end gap-1.5">
                  <DocBadge v={d.visibility} />
                  {d.url && (
                    <a href={d.url} target="_blank" rel="noreferrer" className="text-[11px] text-brand hover:underline">
                      open ↗
                    </a>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
          {rows.length === 0 && (
            <p className="text-sm text-fg-muted">No documents matched. Try a different query or scope.</p>
          )}
        </div>
      )}
    </div>
  );
}

function DocBadge({ v }: { v: MyDoc["visibility"] }) {
  if (v === "indexed") return <Badge tone="ok">indexed</Badge>;
  if (v === "out-of-scope") return <Badge tone="warn">out-of-scope</Badge>;
  return <Badge tone="danger">permission-denied</Badge>;
}
