/*
 * app/page.tsx — landing / marketing + sign-in entry.
 * Owner: SHIVAM ITCS · the PRD frames the product as the "M365 & D365 AI
 * Copilot Workspace"; this hero is the chrome-free front door. The CTA routes
 * to /auth/login, which starts the SSO round-trip (SIMULATE auto-auths a demo
 * user; prod redirects to Entra). Static SSR — no client JS required to read.
 */
import Link from "next/link";
import { Logo } from "@/components/logo";
import { Button } from "@/components/ui/button";

const features = [
  {
    icon: "◈",
    title: "Scoped, governed Copilot",
    body: "Natural-language answers grounded in your M365 & D365 footprint, with click-through source cards and visible cost/trace on every response.",
  },
  {
    icon: "✓",
    title: "Human-in-the-loop writes",
    body: "Record mutations are proposed with a before/after diff and routed through an approval workflow before any write reaches your CRM/SPO.",
  },
  {
    icon: "⚖",
    title: "Per-tenant governance",
    body: "Dept power-users tune scopes, write-tool toggles and approval thresholds; SHIVAM admins own tenants, connectors, LLM order and spend.",
  },
];

export default function LandingPage() {
  return (
    <main className="min-h-screen bg-gradient-to-b from-surface2/60 to-surface">
      <div className="mx-auto flex min-h-screen max-w-5xl flex-col px-6">
        {/* top bar */}
        <header className="flex items-center justify-between py-6">
          <Logo />
          <Link href="/auth/login" className="text-sm text-fg-muted hover:text-fg-strong">
            Sign in →
          </Link>
        </header>

        {/* hero */}
        <section className="flex flex-1 flex-col items-center justify-center py-16 text-center">
          <span className="mb-5 rounded-full border border-border bg-surface2 px-3 py-1 text-xs text-fg-muted">
            SHIVAM ITCS · M365 &amp; D365 AI Copilot Workspace
          </span>
          <h1 className="max-w-3xl text-4xl font-bold leading-tight tracking-tight text-fg-strong sm:text-5xl">
            The AI workspace that knows your tenant&apos;s{" "}
            <span className="text-brand">footprint</span> and respects its{" "}
            <span className="text-brand">guardrails</span>.
          </h1>
          <p className="mt-5 max-w-2xl text-base text-fg-muted">
            Ask anything across SharePoint, OneDrive and Dynamics 365. Every
            answer cites its sources, every write waits for approval, and every
            penny is traceable.
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Link href="/auth/login">
              <Button size="lg">Get started — launch Copilot →</Button>
            </Link>
            <Link href="/auth/login">
              <Button size="lg" variant="outline">Admin console</Button>
            </Link>
          </div>
          <p className="mt-4 text-xs text-fg-muted">
            Demo runs in simulate mode — no credentials required.
          </p>
        </section>

        {/* feature cards */}
        <section className="grid gap-4 pb-16 sm:grid-cols-3">
          {features.map((f) => (
            <div
              key={f.title}
              className="rounded-lg border border-border bg-surface p-5"
            >
              <div className="mb-2 text-2xl" aria-hidden>{f.icon}</div>
              <h3 className="mb-1 font-semibold text-fg-strong">{f.title}</h3>
              <p className="text-sm leading-relaxed text-fg-muted">{f.body}</p>
            </div>
          ))}
        </section>
      </div>
    </main>
  );
}
