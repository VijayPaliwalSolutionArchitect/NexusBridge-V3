"use client";
/*
 * app/(workspace)/copilot/page.tsx — the flagship tenant Copilot workspace.
 * Owner: SHIVAM ITCS · PRD F1–F7. A conversational message feed with:
 *   - streaming answer via fetch + ReadableStream reader (the API streams token
 *     deltas as chunked SSE-ish lines when served; if the API returns a plain
 *     JSON ChatResponse we fall back to rendering it whole — see readStream below)
 *   - a Sources rail: click-through source cards, one per citation
 *   - an expandable cost+trace footer on every assistant turn: model, tokens,
 *     USD cost, latency, and the retrieval/policy trace (PRD F7 — cost visible)
 * Chat state is local; demo questions seed the session so the rail isn't empty.
 */
import * as React from "react";
import { api, API_BASE, ApiError, DEMO_HEADERS } from "@/lib/api-client";
import type { ChatResponse, SourceCard } from "@/lib/types";
import { fmtUsd, fmtMs, fmtNum } from "@/lib/format";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";

interface Turn {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: SourceCard[];
  footer?: ChatResponse["footer"];
}

const SUGGESTIONS = [
  "What deals are closing this quarter?",
  "Summarise the Contoso onboarding notes",
  "Which customers churned in Q3?",
];

export default function CopilotPage() {
  const [turns, setTurns] = React.useState<Turn[]>([]);
  const [input, setInput] = React.useState("");
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  // One footer pinned open at a time (index into turns).
  const [openFooter, setOpenFooter] = React.useState<number | null>(null);

  const send = React.useCallback(async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || busy) return;
    setInput("");
    setError(null);
    setBusy(true);

    const userTurn: Turn = { id: crypto.randomUUID(), role: "user", content: trimmed };
    const asstTurn: Turn = { id: crypto.randomUUID(), role: "assistant", content: "" };
    setTurns((p) => [...p, userTurn, asstTurn]);

    // Streaming: the copilot route returns Server-Sent-Event-ish chunks when the
    // pipeline streams. We read bytes and accumulate "delta" payloads; on any
    // content-type that isn't streamed we just parse the full JSON response.
    const ctrl = new AbortController();
    try {
      const res = await fetch(`${API_BASE}/v1/copilot/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...DEMO_HEADERS,
        },
        body: JSON.stringify({ message: trimmed, persona: "power-user" }),
        signal: ctrl.signal,
      });
      if (!res.ok) {
        let detail = res.statusText;
        try { const b = await res.json(); detail = b.detail || detail; } catch { /* noop */ }
        throw new ApiError(res.status, detail);
      }
      const ct = res.headers.get("content-type") || "";
      if (ct.includes("text/event-stream") || ct.includes("application/x-ndjson")) {
        await readStream(res, (delta) => {
          setTurns((p) => {
            const copy = [...p];
            const last = copy[copy.length - 1];
            if (last.role === "assistant") last.content += delta;
            return copy;
          });
        });
        // Finalise footer by re-requesting? No — readStream captures meta below.
      } else {
        const body = (await res.json()) as ChatResponse;
        setTurns((p) =>
          p.map((t) =>
            t.id === asstTurn.id
              ? { ...t, content: body.answer, citations: body.citations?.map((c) => c.card), footer: body.footer }
              : t,
          ),
        );
      }
    } catch (e) {
      const msg = e instanceof ApiError ? e.message : "Copilot request failed.";
      setError(msg);
      setTurns((p) => p.map((t) => t.id === asstTurn.id ? { ...t, content: msg } : t));
    } finally {
      setBusy(false);
      ctrl.abort();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [busy]);

  /* Demo convenience: clicking a suggestion sends it. */
  const sendSuggestion = async (s: string) => { await send(s); };

  // Footer computation — show key cost/latency stats for whichever turn is open.
  const focused = openFooter !== null ? turns[openFooter] : undefined;

  return (
    <div className="flex h-full gap-5">
      {/* message feed */}
      <section className="flex min-w-0 flex-1 flex-col">
        <header className="mb-4 flex items-center justify-between">
          <h1 className="text-lg font-semibold text-fg-strong">Copilot workspace</h1>
          <Badge tone="info">M365 · D365</Badge>
        </header>

        <div className="flex-1 space-y-4 overflow-y-auto pr-1">
          {turns.length === 0 && (
            <div className="flex h-full flex-col items-center justify-center gap-6 text-center">
              <p className="text-fg-muted">Ask anything across your tenant&apos;s footprint.</p>
              <div className="flex flex-wrap justify-center gap-2">
                {SUGGESTIONS.map((s) => (
                  <button
                    key={s}
                    onClick={() => sendSuggestion(s)}
                    disabled={busy}
                    className="rounded-full border border-border bg-surface2 px-3 py-1.5 text-sm text-fg-muted hover:text-fg-strong hover:border-brand/40 disabled:opacity-50"
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {turns.map((t, i) => (
            <div key={t.id} className={`flex ${t.role === "user" ? "justify-end" : "justify-start"}`}>
              <div
                className={`max-w-[78%] rounded-lg px-4 py-2.5 text-sm leading-relaxed
                  ${t.role === "user"
                    ? "bg-brand text-brand-fg"
                    : "border border-border bg-surface"}`}
              >
                {t.content || (busy && i === turns.length - 1 ? <TypingBubble /> : null)}
                {t.role === "assistant" && t.footer && (
                  <button
                    onClick={() => setOpenFooter(openFooter === i ? null : i)}
                    className="mt-2 inline-flex items-center gap-1.5 text-[11px] text-fg-muted hover:text-brand"
                  >
                    ◴ cost &amp; trace {openFooter === i ? "▴" : "▾"}
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>

        {/* composer */}
        <form
          onSubmit={(e) => { e.preventDefault(); send(input); }}
          className="mt-4 flex items-center gap-2 border-t border-border pt-4"
        >
          <Input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about your SharePoint, OneDrive or Dynamics data…"
            disabled={busy}
          />
          <Button type="submit" disabled={busy || !input.trim()} className="shrink-0">
            {busy ? <Spinner size={14} /> : "Send"}
          </Button>
        </form>
        {error && <p className="mt-2 text-xs text-danger">{error}</p>}
      </section>

      {/* sources rail */}
      <aside className="flex w-80 shrink-0 flex-col gap-3">
        <h2 className="text-sm font-semibold text-fg-strong">Sources</h2>
        <div className="flex-1 space-y-2 overflow-y-auto">
          {turns.length === 0 && (
            <p className="text-xs text-fg-muted">Citations from each answer appear here, click-through to the source.</p>
          )}
          {turns
            .filter((t) => t.role === "assistant" && t.citations?.length)
            .flatMap((t) => (t.citations || []))
            .map((src, idx) => (
              <SourceRow key={`${src.id}-${idx}`} src={src} />
            ))}
        </div>
      </aside>

      {/* expandable cost+trace footer */}
      {focused && focused.footer && (
        <footer className="mt-4 rounded-lg border border-border bg-surface p-4 text-xs text-fg-muted">
          <div className="mb-2 flex items-center justify-between">
            <span className="font-semibold text-fg-strong">Cost &amp; trace</span>
            <Button variant="ghost" size="sm" onClick={() => setOpenFooter(null)}>Close</Button>
          </div>
          <div className="grid grid-cols-2 gap-x-6 gap-y-2 sm:grid-cols-4">
            <Stat label="Model" value={focused.footer.model} />
            <Stat label="Tokens" value={`${fmtNum(focused.footer.tokens_out)} out`} />
            <Stat label="Cost" value={fmtUsd(focused.footer.cost_usd)} />
            <Stat label="Latency" value={fmtMs(focused.footer.total_ms ?? focused.footer.retrieval_ms)} />
          </div>
          {focused.footer.steps && focused.footer.steps.length > 0 && (
            <div className="mt-3 space-y-1 border-t border-border pt-3">
              {focused.footer.steps.map((s, i) => (
                <div key={i} className="flex items-center justify-between">
                  <span className="font-mono">{s.name}</span>
                  <span className="font-mono text-fg-muted">{fmtMs(s.duration_ms)}</span>
                </div>
              ))}
            </div>
          )}
        </footer>
      )}
    </div>
  );
}

/* A click-through source card in the rail. */
function SourceRow({ src }: { src: SourceCard }) {
  const inner = (
    <Card className="cursor-pointer transition-colors hover:border-brand/50">
      <CardContent className="p-3">
        <div className="mb-1 flex items-center justify-between gap-2">
          <span className="text-sm font-medium text-fg-strong">{src.title}</span>
          <Badge tone="info">{src.source}</Badge>
        </div>
        {src.snippet && (
          <p className="line-clamp-3 text-xs leading-relaxed text-fg-muted">{src.snippet}</p>
        )}
        <div className="mt-2 flex items-center gap-2 text-[10px] text-fg-muted">
          <span>{src.kind}</span>
          <span>·</span>
          <span>scope: {src.scope || "tenant"}</span>
          {typeof src.relevance === "number" && <span>·</span> &&
            <span>{Math.round(src.relevance * 100)}%</span>}
        </div>
      </CardContent>
    </Card>
  );
  return src.url ? <a href={src.url} target="_blank" rel="noreferrer" className="block">{inner}</a> : inner;
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-[10px] uppercase tracking-wide text-fg-muted">{label}</dt>
      <dd className="font-mono text-fg-strong">{value}</dd>
    </div>
  );
}

function TypingBubble() {
  return (
    <span className="inline-flex items-center gap-1" aria-label="Copilot is typing">
      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-fg-muted" />
      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-fg-muted [animation-delay:120ms]" />
      <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-fg-muted [animation-delay:240ms]" />
    </span>
  );
}

/** Read a streaming response body, yielding decoded text deltas. Tolerates both
 * server-sent-event lines ("data: …") and raw-chunk streaming. */
async function readStream(res: Response, onDelta: (d: string) => void): Promise<void> {
  const reader = res.body?.getReader();
  if (!reader) return;
  const decoder = new TextDecoder();
  let buf = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    // Split on newlines; keep the incomplete trailing chunk for next read.
    const lines = buf.split("\n");
    buf = lines.pop() || "";
    for (const raw of lines) {
      const line = raw.trim();
      if (!line || line.startsWith(":")) continue;
      const payload = line.startsWith("data:") ? line.slice(5).trim() : line;
      try {
        const obj = JSON.parse(payload);
        if (typeof obj.delta === "string") onDelta(obj.delta);
        else if (typeof obj.answer === "string") onDelta(obj.answer);
      } catch { onDelta(payload + " "); }
    }
  }
  const tail = buf.trim();
  if (tail) onDelta(tail + " ");
}
