"use client";

import * as React from "react";
import Link from "next/link";
import { motion, AnimatePresence } from "framer-motion";
import {
  Bot,
  ShieldCheck,
  Zap,
  Cpu,
  Layers,
  Database,
  CheckCircle2,
  XCircle,
  FileText,
  Activity,
  ArrowRight,
  Sparkles,
  Lock,
  GitBranch,
  Search,
  ExternalLink,
  ChevronRight,
  TrendingUp,
  DollarSign,
  Clock,
} from "lucide-react";
import { Logo } from "@/components/logo";
import { Button } from "@/components/ui/button";

// Demo interactive queries for the live Sandbox preview
interface DemoQuery {
  prompt: string;
  category: string;
  sourceType: string;
  answer: string;
  citation: {
    title: string;
    source: string;
    excerpt: string;
    relevance: string;
  };
  cost: string;
  latency: string;
  model: string;
}

const DEMO_QUERIES: DemoQuery[] = [
  {
    prompt: "Where is the Q3 revenue forecast doc?",
    category: "SharePoint RAG",
    sourceType: "Finance Library",
    answer:
      "The Q3 revenue forecast is located in SharePoint under Finance > Forecasts > Q3_Revenue_Forecast.xlsx [Doc: d1]. Preliminary projections demonstrate a 14% increase in North American enterprise subscriptions.",
    citation: {
      title: "Q3_Revenue_Forecast.xlsx",
      source: "SharePoint / Finance",
      excerpt: "Preliminary Q3 Revenue projections demonstrate 14% increase across North American Enterprise leads.",
      relevance: "98.4%",
    },
    cost: "$0.00042 USD",
    latency: "210 ms",
    model: "claude-3-5-sonnet",
  },
  {
    prompt: "What is Brightline Logistics lead status?",
    category: "Cross-Source Synthesis",
    sourceType: "Dataverse + SharePoint",
    answer:
      "Brightline Logistics is currently recorded as an active Qualified Lead in Dynamics 365 Dataverse with an estimated annual pipeline value of $145,000 [Lead: lead-1]. The executive account brief is stored in SharePoint [Doc: d3].",
    citation: {
      title: "Dataverse Lead #101 + AccountBrief.docx",
      source: "Dynamics 365 + SharePoint",
      excerpt: "Status: Qualified · Deal Size: $145k · SLA: 24h · Key Decision Maker: Operations VP.",
      relevance: "96.8%",
    },
    cost: "$0.00051 USD",
    latency: "235 ms",
    model: "claude-3-5-sonnet",
  },
  {
    prompt: "Summarize O365 adoption issues",
    category: "M365 & Exchange",
    sourceType: "IT Support Repository",
    answer:
      "The primary reported Office 365 adoption friction revolves around Outlook Calendar synchronization latencies on Windows 11 devices following the October tenant migration [Doc: it-9]. All patches are scheduled for rollout this weekend.",
    citation: {
      title: "O365_Adoption_Incident_Log.pdf",
      source: "Exchange / Internal IT",
      excerpt: "Calendar sync latency delta: 4.2s on affected Win11 builds. Mitigation patch staged in deployment ring 2.",
      relevance: "95.1%",
    },
    cost: "$0.00038 USD",
    latency: "185 ms",
    model: "claude-3-5-sonnet",
  },
];

export default function LandingPage() {
  const [activeDemoIndex, setActiveDemoIndex] = React.useState(0);
  const activeQuery = DEMO_QUERIES[activeDemoIndex];

  // Interactive Diff state for Bento Card 4
  const [diffStatus, setDiffStatus] = React.useState<"pending" | "approved" | "denied">("pending");

  // Interactive 5-pool state for Bento Card 3
  const [activePool, setActivePool] = React.useState<"ultra" | "balanced" | "reasoning" | "economy">("balanced");

  return (
    <main className="min-h-screen bg-surface relative overflow-hidden">
      {/* Subtle background ambient mesh */}
      <div className="absolute top-0 left-1/4 w-96 h-96 bg-blue-600/10 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute top-1/3 right-1/4 w-96 h-96 bg-purple-600/10 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute bottom-1/4 left-1/3 w-96 h-96 bg-cyan-600/10 rounded-full blur-3xl pointer-events-none" />

      <div className="relative mx-auto flex min-h-screen max-w-7xl flex-col px-4 sm:px-6 lg:px-8">
        {/* Navigation Header */}
        <header className="flex items-center justify-between py-6 border-b border-border/50 backdrop-blur-md">
          <Logo size={36} />

          <div className="hidden md:flex items-center gap-3">
            <div className="flex items-center gap-2 rounded-full border border-border bg-surface2/80 px-3 py-1 text-xs text-fg-muted">
              <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
              <span>.NET 8 Gateway: <strong className="text-emerald-400 font-mono">0.8ms</strong></span>
              <span className="text-border">|</span>
              <span>Python AI Core: <strong className="text-blue-400 font-mono">Ready</strong></span>
              <span className="text-border">|</span>
              <span>Evals Gate: <strong className="text-cyan-400 font-mono">29/29 PASS</strong></span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <Link
              href="/auth/login"
              className="text-sm font-medium text-fg-muted hover:text-white transition-colors px-3 py-1.5"
            >
              Sign In
            </Link>
            <Link href="/auth/login">
              <Button size="sm" className="bg-gradient-to-r from-blue-600 to-cyan-600 hover:from-blue-500 hover:to-cyan-500 shadow-md shadow-blue-500/20 text-white font-medium">
                Launch Workspace <ArrowRight className="w-3.5 h-3.5 ml-1.5" />
              </Button>
            </Link>
          </div>
        </header>

        {/* Hero Section */}
        <section className="flex flex-col items-center justify-center pt-16 pb-12 text-center">
          <motion.div
            initial={{ opacity: 0, y: 15 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="mb-6 inline-flex items-center gap-2 rounded-full border border-blue-500/30 bg-blue-500/10 px-4 py-1.5 text-xs text-blue-300 shadow-sm shadow-blue-500/10 backdrop-blur-md"
          >
            <Sparkles className="w-3.5 h-3.5 text-cyan-400" />
            <span className="font-semibold">NexusBridge V3 Enterprise Dual-Runtime Platform</span>
            <span className="rounded-full bg-blue-500/20 px-2 py-0.5 text-[10px] text-cyan-300 font-mono">LTS</span>
          </motion.div>

          <motion.h1
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.1 }}
            className="max-w-5xl text-4xl font-extrabold tracking-tight sm:text-6xl lg:text-7xl leading-none"
          >
            Enterprise AI Copilot &amp; Ingress for{" "}
            <span className="bg-gradient-to-r from-blue-400 via-indigo-300 to-cyan-400 bg-clip-text text-transparent">
              M365 &amp; Dynamics 365
            </span>
          </motion.h1>

          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.2 }}
            className="mt-6 max-w-3xl text-base sm:text-xl text-fg-muted leading-relaxed"
          >
            Unifying high-speed <strong>C# (.NET 8 LTS)</strong> edge ingress with <strong>Python Hybrid RAG</strong>,
            cross-source knowledge synthesis across SharePoint &amp; Dataverse, a <strong>5-pool AI budget router</strong>, and governed write actions.
          </motion.p>

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.3 }}
            className="mt-8 flex flex-wrap items-center justify-center gap-4"
          >
            <Link href="/auth/login">
              <Button size="lg" className="bg-gradient-to-r from-blue-600 via-indigo-600 to-cyan-600 hover:opacity-95 text-white font-semibold shadow-xl shadow-blue-600/25 px-8 h-12">
                Launch Copilot Workspace <ArrowRight className="w-4 h-4 ml-2" />
              </Button>
            </Link>
            <Link href="/auth/login">
              <Button size="lg" variant="outline" className="border-border hover:bg-surface2 text-fg-strong h-12 px-6">
                Enterprise Admin Console
              </Button>
            </Link>
          </motion.div>

          <p className="mt-4 text-xs text-fg-muted font-mono">
            Zero-Credential Simulate Mode Active · Golden Enterprise Corpus Seeded
          </p>
        </section>

        {/* Live Interactive Sandbox Preview */}
        <motion.section
          initial={{ opacity: 0, scale: 0.98 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.7, delay: 0.4 }}
          className="mb-20 rounded-2xl border border-border/80 bg-surface2/60 p-4 sm:p-6 backdrop-blur-xl shadow-2xl"
        >
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-4 border-b border-border/60">
            <div className="flex items-center gap-2.5">
              <div className="flex h-3 w-3 gap-1">
                <span className="h-3 w-3 rounded-full bg-rose-500/80" />
                <span className="h-3 w-3 rounded-full bg-amber-500/80" />
                <span className="h-3 w-3 rounded-full bg-emerald-500/80" />
              </div>
              <span className="text-xs font-semibold text-fg-strong ml-2">Live Copilot Workspace Sandbox</span>
            </div>

            {/* Clickable prompt chips */}
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs text-fg-muted font-medium mr-1">Try Golden Queries:</span>
              {DEMO_QUERIES.map((q, idx) => (
                <button
                  key={q.prompt}
                  onClick={() => setActiveDemoIndex(idx)}
                  className={`rounded-lg px-2.5 py-1 text-xs font-medium transition-all ${
                    activeDemoIndex === idx
                      ? "bg-blue-600 text-white shadow-sm shadow-blue-500/30"
                      : "bg-surface3/80 text-fg-muted hover:text-white hover:bg-surface3"
                  }`}
                >
                  {q.category}
                </button>
              ))}
            </div>
          </div>

          <div className="pt-6 grid gap-6 lg:grid-cols-3">
            {/* Main Answer Area */}
            <div className="lg:col-span-2 space-y-4">
              <div className="flex items-start gap-3">
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-blue-600/20 text-cyan-400 border border-blue-500/30">
                  <Bot className="h-4 w-4" />
                </div>
                <div className="flex-1 space-y-2">
                  <div className="rounded-xl border border-border/70 bg-surface3/50 p-4 text-left">
                    <p className="text-xs font-medium text-cyan-400 font-mono mb-1">
                      Query: &ldquo;{activeQuery.prompt}&rdquo;
                    </p>
                    <p className="text-sm text-fg-strong leading-relaxed">
                      {activeQuery.answer}
                    </p>
                  </div>

                  {/* Real-time cost & telemetry disclosure */}
                  <div className="flex flex-wrap items-center gap-4 text-[11px] text-fg-muted px-2 font-mono">
                    <span className="flex items-center gap-1 text-emerald-400">
                      <DollarSign className="w-3 h-3" /> Cost: {activeQuery.cost}
                    </span>
                    <span className="flex items-center gap-1 text-blue-400">
                      <Clock className="w-3 h-3" /> Latency: {activeQuery.latency}
                    </span>
                    <span className="flex items-center gap-1 text-purple-400">
                      <Cpu className="w-3 h-3" /> Model: {activeQuery.model}
                    </span>
                    <span className="flex items-center gap-1 text-cyan-400">
                      <ShieldCheck className="w-3 h-3" /> Grounded: 100%
                    </span>
                  </div>
                </div>
              </div>
            </div>

            {/* Source Card Drawer */}
            <div className="rounded-xl border border-border/70 bg-surface3/70 p-4 text-left flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-fg-muted">
                    Verified Citation Card
                  </span>
                  <span className="rounded-md bg-emerald-500/15 border border-emerald-500/30 px-1.5 py-0.5 text-[10px] font-mono text-emerald-400">
                    Match: {activeQuery.citation.relevance}
                  </span>
                </div>
                <div className="flex items-center gap-2 text-sm font-semibold text-fg-strong mb-1">
                  <FileText className="w-4 h-4 text-blue-400 shrink-0" />
                  <span className="truncate">{activeQuery.citation.title}</span>
                </div>
                <p className="text-xs text-cyan-400 font-mono mb-2">
                  Source: {activeQuery.citation.source}
                </p>
                <p className="text-xs text-fg-muted leading-relaxed bg-surface2/60 p-2.5 rounded-lg border border-border/40 italic">
                  &ldquo;{activeQuery.citation.excerpt}&rdquo;
                </p>
              </div>

              <div className="pt-3 border-t border-border/50 flex items-center justify-between text-xs text-fg-muted">
                <span className="flex items-center gap-1 text-[11px]">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" /> Click-Through Verified
                </span>
                <span className="text-blue-400 font-medium hover:underline cursor-pointer flex items-center gap-0.5">
                  Inspect Excerpt <ExternalLink className="w-3 h-3" />
                </span>
              </div>
            </div>
          </div>
        </motion.section>

        {/* Bento Grid Features Section */}
        <section className="mb-24">
          <div className="text-center mb-12">
            <h2 className="text-3xl font-bold tracking-tight sm:text-4xl text-fg-strong">
              Enterprise Architecture Bento
            </h2>
            <p className="mt-3 text-base text-fg-muted max-w-2xl mx-auto">
              Engineered across 5 distinct bands to resolve enterprise security, performance, and compliance mandates.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {/* Bento Card 1: .NET 8 Edge Ingress (Span 2) */}
            <div className="lg:col-span-2 rounded-2xl border border-border/80 bg-surface2/70 p-6 backdrop-blur-xl relative overflow-hidden group hover:border-blue-500/40 transition-all">
              <div className="flex items-start justify-between mb-4">
                <div>
                  <span className="inline-flex items-center gap-1.5 rounded-md bg-blue-500/10 border border-blue-500/20 px-2.5 py-1 text-xs font-semibold text-blue-400 mb-2">
                    <Zap className="w-3.5 h-3.5 text-cyan-400" /> Band 1: High-Performance Edge
                  </span>
                  <h3 className="text-xl font-bold text-fg-strong">
                    .NET 8 Ingress &amp; Media WebSocket Pump
                  </h3>
                  <p className="text-sm text-fg-muted mt-1 max-w-xl">
                    RFC-compliant Twilio HMAC-SHA1 signature verification, sub-millisecond DID-to-persona tenant routing, and a 20ms audio frame pump.
                  </p>
                </div>

                <div className="flex items-center gap-1 h-6">
                  {[...Array(8)].map((_, i) => (
                    <span
                      key={i}
                      className="wave-bar w-1 rounded-full bg-gradient-to-t from-blue-500 to-cyan-400 animate-soundwave"
                    />
                  ))}
                </div>
              </div>

              {/* Interactive Telemetry Box */}
              <div className="grid sm:grid-cols-3 gap-3 pt-4 border-t border-border/50 text-xs">
                <div className="rounded-xl bg-surface3/60 p-3 border border-border/40">
                  <span className="block text-fg-muted mb-1 font-mono">HMAC-SHA1 Security</span>
                  <span className="text-emerald-400 font-semibold flex items-center gap-1">
                    <ShieldCheck className="w-3.5 h-3.5" /> Timing-Safe Verified
                  </span>
                </div>
                <div className="rounded-xl bg-surface3/60 p-3 border border-border/40">
                  <span className="block text-fg-muted mb-1 font-mono">DID Route Cache</span>
                  <span className="text-cyan-400 font-semibold font-mono">0.8 ms Redis Hit</span>
                </div>
                <div className="rounded-xl bg-surface3/60 p-3 border border-border/40">
                  <span className="block text-fg-muted mb-1 font-mono">Media Stream Audio</span>
                  <span className="text-purple-400 font-semibold font-mono">20ms Frame Buffer</span>
                </div>
              </div>
            </div>

            {/* Bento Card 2: Hybrid RAG Fusion */}
            <div className="rounded-2xl border border-border/80 bg-surface2/70 p-6 backdrop-blur-xl group hover:border-cyan-500/40 transition-all flex flex-col justify-between">
              <div>
                <span className="inline-flex items-center gap-1.5 rounded-md bg-cyan-500/10 border border-cyan-500/20 px-2.5 py-1 text-xs font-semibold text-cyan-400 mb-2">
                  <Search className="w-3.5 h-3.5" /> Band 3: Hybrid Retrieval
                </span>
                <h3 className="text-xl font-bold text-fg-strong">
                  Reciprocal Rank Fusion (k=60)
                </h3>
                <p className="text-sm text-fg-muted mt-1">
                  Dense semantic embeddings (<code>bge-m3</code>) combined with sparse BM25 lexical keyword matching without score distortion.
                </p>
              </div>

              <div className="space-y-2 pt-4 border-t border-border/50 text-xs font-mono">
                <div className="flex items-center justify-between text-fg-muted">
                  <span>Dense Vector (bge-m3)</span>
                  <span className="text-blue-400">1024 dims</span>
                </div>
                <div className="flex items-center justify-between text-fg-muted">
                  <span>Sparse Lexical (BM25)</span>
                  <span className="text-emerald-400">Exact Match</span>
                </div>
                <div className="flex items-center justify-between text-fg-muted">
                  <span>Cross-Encoder Rerank</span>
                  <span className="text-cyan-400">bge-reranker-v2</span>
                </div>
              </div>
            </div>

            {/* Bento Card 3: 5-Pool Budget Router */}
            <div className="rounded-2xl border border-border/80 bg-surface2/70 p-6 backdrop-blur-xl group hover:border-purple-500/40 transition-all flex flex-col justify-between">
              <div>
                <span className="inline-flex items-center gap-1.5 rounded-md bg-purple-500/10 border border-purple-500/20 px-2.5 py-1 text-xs font-semibold text-purple-400 mb-2">
                  <Cpu className="w-3.5 h-3.5" /> Cost Governance
                </span>
                <h3 className="text-xl font-bold text-fg-strong">
                  5-Pool AI Budget Router
                </h3>
                <p className="text-sm text-fg-muted mt-1">
                  Dynamic fallback across 5 tiers with hard monthly spending caps and zero unexpected bills.
                </p>
              </div>

              {/* Pool Selector Interactive */}
              <div className="pt-4 border-t border-border/50">
                <div className="grid grid-cols-2 gap-1.5 text-xs font-mono mb-3">
                  {[
                    { id: "ultra", name: "Ultra-Fast", latency: "<400ms" },
                    { id: "balanced", name: "Balanced", latency: "Copilot" },
                    { id: "reasoning", name: "Reasoning", latency: "o1/o3" },
                    { id: "economy", name: "Economy", latency: "Offline" },
                  ].map((p) => (
                    <button
                      key={p.id}
                      onClick={() => setActivePool(p.id as any)}
                      className={`rounded-lg p-2 text-left transition-all ${
                        activePool === p.id
                          ? "bg-purple-600/20 border border-purple-500/40 text-purple-300"
                          : "bg-surface3/50 text-fg-muted border border-transparent"
                      }`}
                    >
                      <div className="font-semibold">{p.name}</div>
                      <div className="text-[10px] text-fg-muted">{p.latency}</div>
                    </button>
                  ))}
                </div>
                <div className="flex items-center justify-between text-[11px] font-mono text-emerald-400">
                  <span>Hard Cap: $100.00/mo</span>
                  <span>Spend: $14.20 (14.2%)</span>
                </div>
              </div>
            </div>

            {/* Bento Card 4: Governed Writes & Visual Diffs (Span 2) */}
            <div className="lg:col-span-2 rounded-2xl border border-border/80 bg-surface2/70 p-6 backdrop-blur-xl relative overflow-hidden group hover:border-emerald-500/40 transition-all">
              <div className="flex items-start justify-between mb-4">
                <div>
                  <span className="inline-flex items-center gap-1.5 rounded-md bg-emerald-500/10 border border-emerald-500/20 px-2.5 py-1 text-xs font-semibold text-emerald-400 mb-2">
                    <ShieldCheck className="w-3.5 h-3.5" /> Human-in-the-Loop
                  </span>
                  <h3 className="text-xl font-bold text-fg-strong">
                    Governed Writes &amp; Before/After Diff Inspector
                  </h3>
                  <p className="text-sm text-fg-muted mt-1 max-w-xl">
                    LLMs can never directly commit changes to Dynamics 365 or SharePoint. Proposed mutations generate structured before/after diffs requiring affirmative human approval.
                  </p>
                </div>

                <span className={`px-2.5 py-1 rounded-full text-xs font-mono font-semibold ${
                  diffStatus === "pending"
                    ? "bg-amber-500/20 text-amber-300 border border-amber-500/30"
                    : diffStatus === "approved"
                    ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30"
                    : "bg-rose-500/20 text-rose-300 border border-rose-500/30"
                }`}>
                  Status: {diffStatus.toUpperCase()}
                </span>
              </div>

              {/* Visual Diff Simulator */}
              <div className="rounded-xl border border-border/60 bg-surface3/70 p-3 text-xs font-mono space-y-2">
                <div className="flex items-center justify-between text-fg-muted pb-1 border-b border-border/40">
                  <span>Target: Dynamics 365 Dataverse (Lead #101)</span>
                  <span>Actor: sales-rep-1</span>
                </div>
                <div className="grid grid-cols-2 gap-2 text-xs">
                  <div className="p-2 rounded bg-rose-500/10 border border-rose-500/20 text-rose-300">
                    <span className="block text-[10px] text-fg-muted uppercase">Before</span>
                    <span className="line-through">status: &quot;Open - Not Contacted&quot;</span>
                  </div>
                  <div className="p-2 rounded bg-emerald-500/10 border border-emerald-500/20 text-emerald-300">
                    <span className="block text-[10px] text-fg-muted uppercase">After</span>
                    <span className="font-semibold">status: &quot;Qualified&quot;</span>
                  </div>
                </div>

                <div className="pt-2 flex items-center justify-end gap-2">
                  <button
                    onClick={() => setDiffStatus("denied")}
                    className="px-3 py-1 rounded bg-surface border border-border text-fg-muted hover:text-white text-xs font-sans transition-colors"
                  >
                    Deny
                  </button>
                  <button
                    onClick={() => setDiffStatus("approved")}
                    className="px-3 py-1 rounded bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-sans font-medium transition-colors shadow-sm shadow-emerald-600/30"
                  >
                    Approve Mutation
                  </button>
                </div>
              </div>
            </div>

            {/* Bento Card 5: FastMCP & Enterprise Connectors */}
            <div className="rounded-2xl border border-border/80 bg-surface2/70 p-6 backdrop-blur-xl group hover:border-blue-500/40 transition-all flex flex-col justify-between">
              <div>
                <span className="inline-flex items-center gap-1.5 rounded-md bg-blue-500/10 border border-blue-500/20 px-2.5 py-1 text-xs font-semibold text-blue-400 mb-2">
                  <GitBranch className="w-3.5 h-3.5" /> Extensibility
                </span>
                <h3 className="text-xl font-bold text-fg-strong">
                  FastMCP &amp; Connectors
                </h3>
                <p className="text-sm text-fg-muted mt-1">
                  Model Context Protocol tools with deny-by-default execution guards and pre-built n8n automations.
                </p>
              </div>

              <div className="pt-4 border-t border-border/50 space-y-1.5 text-xs font-mono">
                <div className="flex items-center gap-2 text-fg-muted">
                  <CheckCircle2 className="w-3.5 h-3.5 text-blue-400" /> Microsoft Graph SDK
                </div>
                <div className="flex items-center gap-2 text-fg-muted">
                  <CheckCircle2 className="w-3.5 h-3.5 text-cyan-400" /> Dynamics 365 Dataverse OData
                </div>
                <div className="flex items-center gap-2 text-fg-muted">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" /> n8n Webhook Automations
                </div>
              </div>
            </div>

            {/* Bento Card 6: Physical Multi-Tenant Isolation */}
            <div className="rounded-2xl border border-border/80 bg-surface2/70 p-6 backdrop-blur-xl group hover:border-cyan-500/40 transition-all flex flex-col justify-between">
              <div>
                <span className="inline-flex items-center gap-1.5 rounded-md bg-cyan-500/10 border border-cyan-500/20 px-2.5 py-1 text-xs font-semibold text-cyan-400 mb-2">
                  <Lock className="w-3.5 h-3.5" /> HIPAA &amp; DPDP Ready
                </span>
                <h3 className="text-xl font-bold text-fg-strong">
                  Multi-Tenant Isolation
                </h3>
                <p className="text-sm text-fg-muted mt-1">
                  Dual-plane data isolation via PostgreSQL Row-Level Security and dedicated Qdrant vector collections.
                </p>
              </div>

              <div className="pt-4 border-t border-border/50 space-y-1.5 text-xs font-mono">
                <div className="flex items-center justify-between text-fg-muted">
                  <span>PostgreSQL</span>
                  <span className="text-cyan-400">RLS Policies</span>
                </div>
                <div className="flex items-center justify-between text-fg-muted">
                  <span>Qdrant</span>
                  <span className="text-emerald-400">tenant_&#123;id&#125;_docs</span>
                </div>
                <div className="flex items-center justify-between text-fg-muted">
                  <span>Redis Cache</span>
                  <span className="text-purple-400">t:&#123;id&#125;: prefix</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Verification & Metrics Banner */}
        <section className="mb-20 rounded-2xl border border-border/80 bg-gradient-to-r from-blue-900/20 via-surface2 to-purple-900/20 p-8 backdrop-blur-xl">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-6 text-center">
            <div>
              <div className="text-3xl sm:text-4xl font-extrabold text-cyan-400 font-mono">29 / 29</div>
              <div className="text-xs text-fg-muted mt-1 font-medium">Tests Passing (100% Green)</div>
            </div>
            <div>
              <div className="text-3xl sm:text-4xl font-extrabold text-emerald-400 font-mono">&lt; 1.5s</div>
              <div className="text-xs text-fg-muted mt-1 font-medium">Evals-Gate Verification</div>
            </div>
            <div>
              <div className="text-3xl sm:text-4xl font-extrabold text-blue-400 font-mono">0%</div>
              <div className="text-xs text-fg-muted mt-1 font-medium">Hallucinations with Citations</div>
            </div>
            <div>
              <div className="text-3xl sm:text-4xl font-extrabold text-purple-400 font-mono">100%</div>
              <div className="text-xs text-fg-muted mt-1 font-medium">Human-Governed Writes</div>
            </div>
          </div>
        </section>

        {/* Footer */}
        <footer className="border-t border-border/60 py-10 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-fg-muted">
          <div className="flex items-center gap-3">
            <Logo size={24} />
            <span>&copy; 2026 SHIVAM ITCS. Principal Architect: Vijay Paliwal. All rights reserved.</span>
          </div>

          <div className="flex items-center gap-6">
            <Link href="/copilot" className="hover:text-fg-strong transition-colors">Copilot</Link>
            <Link href="/approvals" className="hover:text-fg-strong transition-colors">Approvals</Link>
            <Link href="/admin" className="hover:text-fg-strong transition-colors">Admin Console</Link>
            <a
              href="https://github.com/VijayPaliwalSolutionArchitect/NexusBridge-V2.git"
              target="_blank"
              rel="noopener noreferrer"
              className="text-cyan-400 hover:underline flex items-center gap-1 font-mono"
            >
              GitHub <ExternalLink className="w-3 h-3" />
            </a>
          </div>
        </footer>
      </div>
    </main>
  );
}
