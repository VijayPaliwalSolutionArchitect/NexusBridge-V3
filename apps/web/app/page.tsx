/*
 * app/page.tsx — landing / marketing + sign-in entry.
 * Owner: Vijay Paliwal / SHIVAM ITCS · NexusBridge V3 Enterprise Dual-Runtime Platform.
 */
import Link from "next/link";
import { Logo } from "@/components/logo";
import { Button } from "@/components/ui/button";

const features = [
  {
    icon: "⚡",
    title: ".NET 8 Ingress & Edge Gateway",
    body: "Ultra-low latency edge gateway (port 8085) with Twilio HMAC-SHA1 signature verification, 20ms WebSocket media pump, and Graph change notifications.",
  },
  {
    icon: "◈",
    title: "Hybrid RAG & Cross-Source Synthesis",
    body: "Reciprocal Rank Fusion across SharePoint documents, OneDrive, and Dynamics 365 Dataverse leads/accounts with guaranteed citation grounding.",
  },
  {
    icon: "✓",
    title: "Human-in-the-Loop Governed Writes",
    body: "Record mutations are proposed with visual before/after diffs and require affirmative approval before committing changes to Dataverse or SharePoint.",
  },
  {
    icon: "⚖",
    title: "5-Pool AI Budget Router",
    body: "Tiered fallback across Ultra-Fast, Balanced, High-Reasoning, Economy, and Offline pools with strict spending caps and transparent audit trails.",
  },
  {
    icon: "🛡",
    title: "Multi-Tenant Security & Isolation",
    body: "Dual-layer isolation: PostgreSQL row-level security and Qdrant tenant collection hashing with department-scoped RBAC.",
  },
  {
    icon: "🔌",
    title: "FastMCP & n8n Enterprise Connectors",
    body: "Extensible Model Context Protocol tool execution engine with pre-integrated n8n automation workflows for Dynamics 365 and Office 365.",
  },
];

export default function LandingPage() {
  return (
    <main className="min-h-screen bg-gradient-to-b from-surface2/60 via-surface to-surface">
      <div className="mx-auto flex min-h-screen max-w-6xl flex-col px-6">
        {/* top bar */}
        <header className="flex items-center justify-between py-6">
          <Logo size={32} />
          <div className="flex items-center gap-4">
            <span className="hidden text-xs text-fg-muted sm:inline-block">
              .NET 8 Gateway (8085) · Python AI Core (8090) · Next.js (3000)
            </span>
            <Link href="/auth/login" className="text-sm font-medium text-brand hover:underline">
              Sign in →
            </Link>
          </div>
        </header>

        {/* hero */}
        <section className="flex flex-1 flex-col items-center justify-center py-16 text-center">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-border bg-surface2 px-4 py-1.5 text-xs text-fg-muted shadow-sm">
            <span className="inline-block h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
            <span>NexusBridge V3 Enterprise Dual-Runtime Platform</span>
          </div>
          <h1 className="max-w-4xl text-4xl font-extrabold leading-tight tracking-tight text-fg-strong sm:text-6xl">
            Enterprise AI Copilot &amp; Ingress for{" "}
            <span className="bg-gradient-to-r from-blue-400 via-indigo-300 to-teal-400 bg-clip-text text-transparent">
              M365 &amp; Dynamics 365
            </span>
          </h1>
          <p className="mt-6 max-w-2xl text-lg text-fg-muted">
            Unifying high-speed .NET 8 telephony and webhook ingress with Python hybrid RAG,
            cross-source knowledge synthesis, and strict human-in-the-loop write governance.
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
            <Link href="/auth/login">
              <Button size="lg" className="shadow-lg shadow-brand/20">Launch Copilot Workspace →</Button>
            </Link>
            <Link href="/auth/login">
              <Button size="lg" variant="outline">Enterprise Admin Console</Button>
            </Link>
          </div>
          <p className="mt-4 text-xs text-fg-muted">
            Includes Simulate Mode with full golden datasets — zero external credentials required for local dev.
          </p>
        </section>

        {/* feature cards */}
        <section className="grid gap-5 pb-16 sm:grid-cols-2 lg:grid-cols-3">
          {features.map((f) => (
            <div
              key={f.title}
              className="group rounded-xl border border-border bg-surface/80 p-6 backdrop-blur-sm transition-all hover:border-brand/40 hover:shadow-md hover:shadow-brand/5"
            >
              <div className="mb-3 text-2xl" aria-hidden>{f.icon}</div>
              <h3 className="mb-1.5 text-base font-semibold text-fg-strong group-hover:text-brand transition-colors">
                {f.title}
              </h3>
              <p className="text-sm leading-relaxed text-fg-muted">{f.body}</p>
            </div>
          ))}
        </section>
      </div>
    </main>
  );
}
