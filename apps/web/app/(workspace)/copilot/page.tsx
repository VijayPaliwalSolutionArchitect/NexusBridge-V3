"use client";

import * as React from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Bot,
  User,
  Sparkles,
  Clock,
  DollarSign,
  Cpu,
  FileText,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Send,
  ShieldCheck,
  Search,
} from "lucide-react";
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
  "Where is the Q3 revenue forecast doc?",
  "What is Brightline Logistics lead status?",
  "Summarize O365 adoption issues",
  "Show active deals closing this quarter",
];

export default function CopilotPage() {
  const [turns, setTurns] = React.useState<Turn[]>([]);
  const [input, setInput] = React.useState("");
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [openFooter, setOpenFooter] = React.useState<number | null>(null);
  const messagesEndRef = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [turns, busy]);

  const send = React.useCallback(async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || busy) return;
    setInput("");
    setError(null);
    setBusy(true);

    const userTurn: Turn = { id: crypto.randomUUID(), role: "user", content: trimmed };
    const asstTurn: Turn = { id: crypto.randomUUID(), role: "assistant", content: "" };
    setTurns((p) => [...p, userTurn, asstTurn]);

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
        try {
          const b = await res.json();
          detail = b.detail || detail;
        } catch { /* noop */ }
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
      setTurns((p) => p.map((t) => (t.id === asstTurn.id ? { ...t, content: msg } : t)));
    } finally {
      setBusy(false);
      ctrl.abort();
    }
  }, [busy]);

  const sendSuggestion = async (s: string) => {
    await send(s);
  };

  const focused = openFooter !== null ? turns[openFooter] : undefined;

  return (
    <div className="flex h-[calc(100vh-2.5rem)] gap-6">
      {/* Main Conversation Stream */}
      <section className="flex min-w-0 flex-1 flex-col rounded-2xl border border-border/80 bg-surface/70 backdrop-blur-xl p-5 shadow-xl">
        <header className="mb-4 flex items-center justify-between pb-3 border-b border-border/60">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600/20 text-cyan-400 border border-blue-500/30">
              <Bot className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-bold text-fg-strong flex items-center gap-2">
                Copilot Intelligence Workspace
                <span className="rounded-full bg-emerald-500/15 border border-emerald-500/30 px-2 py-0.5 text-[10px] text-emerald-400 font-mono">
                  Grounding: Active
                </span>
              </h1>
              <p className="text-xs text-fg-muted">
                Cross-source synthesis across SharePoint, OneDrive, and Dynamics 365 Dataverse
              </p>
            </div>
          </div>

          <div className="hidden sm:flex items-center gap-2 text-xs font-mono text-fg-muted">
            <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
            <span>5-Pool Budget Router: <strong className="text-cyan-400">Balanced</strong></span>
          </div>
        </header>

        {/* Message Feed */}
        <div className="flex-1 space-y-4 overflow-y-auto pr-2">
          {turns.length === 0 && (
            <div className="flex h-full flex-col items-center justify-center gap-6 text-center max-w-xl mx-auto">
              <div className="h-16 w-16 rounded-2xl bg-gradient-to-tr from-blue-600/20 to-cyan-500/20 border border-blue-500/30 flex items-center justify-center text-cyan-400 shadow-xl shadow-blue-500/10">
                <Sparkles className="h-8 w-8" />
              </div>
              <div>
                <h3 className="text-lg font-bold text-fg-strong mb-1">
                  How can NexusBridge assist your enterprise today?
                </h3>
                <p className="text-sm text-fg-muted leading-relaxed">
                  Ask natural language questions across your tenant&apos;s footprint. Every answer cites verified sources, every write requires approval, and every penny of spend is traceable.
                </p>
              </div>

              {/* Suggestion Chips */}
              <div className="flex flex-wrap justify-center gap-2 pt-2">
                {SUGGESTIONS.map((s) => (
                  <button
                    key={s}
                    onClick={() => sendSuggestion(s)}
                    disabled={busy}
                    className="rounded-xl border border-border/80 bg-surface2/70 px-3.5 py-2 text-xs font-medium text-fg-muted hover:text-white hover:border-blue-500/40 hover:bg-surface3/80 transition-all shadow-sm"
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          <AnimatePresence>
            {turns.map((t, i) => (
              <motion.div
                key={t.id}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.3 }}
                className={`flex gap-3 ${t.role === "user" ? "justify-end" : "justify-start"}`}
              >
                {t.role === "assistant" && (
                  <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-blue-600/20 text-cyan-400 border border-blue-500/30 mt-1">
                    <Bot className="h-4 w-4" />
                  </div>
                )}

                <div
                  className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                    t.role === "user"
                      ? "bg-gradient-to-r from-blue-600 to-indigo-600 text-white shadow-md shadow-blue-600/20"
                      : "border border-border/80 bg-surface2/80 text-fg-strong shadow-sm"
                  }`}
                >
                  <p className="whitespace-pre-wrap">{t.content || (busy && i === turns.length - 1 ? <TypingBubble /> : null)}</p>

                  {t.role === "assistant" && t.footer && (
                    <div className="mt-3 pt-2 border-t border-border/50 flex items-center justify-between text-[11px] font-mono text-fg-muted">
                      <div className="flex items-center gap-3">
                        <span className="text-emerald-400 flex items-center gap-1">
                          <DollarSign className="w-3 h-3" /> {fmtUsd(t.footer.cost_usd)}
                        </span>
                        <span className="text-blue-400 flex items-center gap-1">
                          <Clock className="w-3 h-3" /> {fmtMs(t.footer.total_ms ?? t.footer.retrieval_ms)}
                        </span>
                      </div>
                      <button
                        onClick={() => setOpenFooter(openFooter === i ? null : i)}
                        className="inline-flex items-center gap-1 text-cyan-400 hover:underline"
                      >
                        <span>Telemetry</span>
                        {openFooter === i ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
                      </button>
                    </div>
                  )}
                </div>

                {t.role === "user" && (
                  <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-surface2 text-fg-muted border border-border mt-1">
                    <User className="h-4 w-4" />
                  </div>
                )}
              </motion.div>
            ))}
          </AnimatePresence>
          <div ref={messagesEndRef} />
        </div>

        {/* Composer Form */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            send(input);
          }}
          className="mt-4 flex items-center gap-2 border-t border-border/60 pt-4"
        >
          <Input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about your SharePoint documents, OneDrive, or Dynamics CRM..."
            disabled={busy}
            className="bg-surface2/60 border-border/80 text-fg-strong placeholder:text-fg-muted/60 h-11 rounded-xl"
          />
          <Button
            type="submit"
            disabled={busy || !input.trim()}
            className="shrink-0 h-11 px-5 rounded-xl bg-gradient-to-r from-blue-600 to-cyan-600 hover:opacity-95 text-white font-medium"
          >
            {busy ? <Spinner size={16} /> : <Send className="w-4 h-4" />}
          </Button>
        </form>
        {error && <p className="mt-2 text-xs text-rose-400">{error}</p>}
      </section>

      {/* Sources Rail & Telemetry Drawer */}
      <aside className="hidden lg:flex w-84 shrink-0 flex-col gap-4">
        {/* Source Cards */}
        <div className="flex-1 rounded-2xl border border-border/80 bg-surface/70 backdrop-blur-xl p-4 shadow-xl flex flex-col">
          <div className="flex items-center justify-between pb-3 border-b border-border/60">
            <div className="flex items-center gap-2">
              <Search className="w-4 h-4 text-cyan-400" />
              <h2 className="text-sm font-bold text-fg-strong">Cited Knowledge</h2>
            </div>
            <span className="text-[11px] font-mono text-fg-muted">Hybrid RRF</span>
          </div>

          <div className="flex-1 space-y-3 overflow-y-auto pt-3">
            {turns.length === 0 && (
              <p className="text-xs text-fg-muted text-center py-8">
                Click-through source cards from your queries will appear here.
              </p>
            )}
            {turns
              .filter((t) => t.role === "assistant" && t.citations?.length)
              .flatMap((t) => t.citations || [])
              .map((src, idx) => (
                <SourceRow key={`${src.id}-${idx}`} src={src} />
              ))}
          </div>
        </div>

        {/* Telemetry Drawer when open */}
        {focused && focused.footer && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            className="rounded-2xl border border-border/80 bg-surface2/90 p-4 text-xs font-mono shadow-xl space-y-3"
          >
            <div className="flex items-center justify-between pb-2 border-b border-border/60">
              <span className="font-bold text-fg-strong flex items-center gap-1.5">
                <Cpu className="w-3.5 h-3.5 text-purple-400" /> Trace Execution Details
              </span>
              <button onClick={() => setOpenFooter(null)} className="text-fg-muted hover:text-white">
                ✕
              </button>
            </div>

            <div className="grid grid-cols-2 gap-2 text-[11px]">
              <div>
                <span className="text-fg-muted block">Model:</span>
                <span className="text-purple-300 font-semibold">{focused.footer.model}</span>
              </div>
              <div>
                <span className="text-fg-muted block">Tokens Out:</span>
                <span className="text-cyan-300 font-semibold">{fmtNum(focused.footer.tokens_out)}</span>
              </div>
              <div>
                <span className="text-fg-muted block">USD Spend:</span>
                <span className="text-emerald-300 font-semibold">{fmtUsd(focused.footer.cost_usd)}</span>
              </div>
              <div>
                <span className="text-fg-muted block">Total Time:</span>
                <span className="text-blue-300 font-semibold">{fmtMs(focused.footer.total_ms ?? focused.footer.retrieval_ms)}</span>
              </div>
            </div>

            {focused.footer.steps && focused.footer.steps.length > 0 && (
              <div className="pt-2 border-t border-border/50 space-y-1">
                {focused.footer.steps.map((s, i) => (
                  <div key={i} className="flex items-center justify-between text-[10px]">
                    <span className="text-fg-muted">{s.name}</span>
                    <span className="text-cyan-400">{fmtMs(s.duration_ms)}</span>
                  </div>
                ))}
              </div>
            )}
          </motion.div>
        )}
      </aside>
    </div>
  );
}

function SourceRow({ src }: { src: SourceCard }) {
  const inner = (
    <div className="glass-card-interactive rounded-xl p-3 border border-border/60 hover:border-blue-500/40 text-left cursor-pointer">
      <div className="flex items-center justify-between gap-2 mb-1.5">
        <span className="text-xs font-bold text-fg-strong truncate flex items-center gap-1.5">
          <FileText className="w-3.5 h-3.5 text-blue-400 shrink-0" />
          {src.title}
        </span>
        <span className="rounded bg-blue-500/15 text-blue-300 border border-blue-500/30 px-1.5 py-0.5 text-[9px] font-mono">
          {src.source}
        </span>
      </div>

      {src.snippet && (
        <p className="line-clamp-2 text-[11px] leading-relaxed text-fg-muted mb-2 italic">
          &ldquo;{src.snippet}&rdquo;
        </p>
      )}

      <div className="flex items-center justify-between text-[10px] text-fg-muted pt-1 border-t border-border/40 font-mono">
        <span>Scope: {src.scope || "tenant"}</span>
        {typeof src.relevance === "number" && (
          <span className="text-emerald-400 font-semibold">
            {Math.round(src.relevance * 100)}% match
          </span>
        )}
      </div>
    </div>
  );

  return src.url ? (
    <a href={src.url} target="_blank" rel="noreferrer" className="block">
      {inner}
    </a>
  ) : (
    inner
  );
}

function TypingBubble() {
  return (
    <span className="inline-flex items-center gap-1.5 py-1" aria-label="Copilot is thinking">
      <span className="h-2 w-2 animate-bounce rounded-full bg-cyan-400" />
      <span className="h-2 w-2 animate-bounce rounded-full bg-blue-400 [animation-delay:150ms]" />
      <span className="h-2 w-2 animate-bounce rounded-full bg-purple-400 [animation-delay:300ms]" />
    </span>
  );
}

async function readStream(res: Response, onDelta: (d: string) => void): Promise<void> {
  const reader = res.body?.getReader();
  if (!reader) return;
  const decoder = new TextDecoder();
  let buf = "";

  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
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
      } catch {
        onDelta(payload + " ");
      }
    }
  }

  const tail = buf.trim();
  if (tail) onDelta(tail + " ");
}
