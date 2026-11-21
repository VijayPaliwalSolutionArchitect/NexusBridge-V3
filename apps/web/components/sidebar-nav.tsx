"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { motion } from "framer-motion";
import {
  Bot,
  FileText,
  BookmarkCheck,
  CheckSquare,
  ShieldCheck,
  Settings,
  Activity,
  LogOut,
  ExternalLink,
  ChevronRight,
} from "lucide-react";
import { Logo } from "./logo";

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: string;
}

const tenantLinks: NavItem[] = [
  { href: "/copilot", label: "AI Copilot", icon: Bot, badge: "Dual-RAG" },
  { href: "/my-docs", label: "Corpus Documents", icon: FileText },
  { href: "/saved-queries", label: "Saved Queries & Digests", icon: BookmarkCheck },
  { href: "/approvals", label: "Write Approvals", icon: CheckSquare, badge: "Governed" },
  { href: "/governance", label: "Governance & Scopes", icon: ShieldCheck },
];

const adminLinks: NavItem[] = [
  { href: "/admin", label: "Enterprise Console", icon: Settings },
];

export function SidebarNav({ persona = "tenant" }: { persona?: "tenant" | "admin" | "both" }) {
  const pathname = usePathname();

  return (
    <aside className="flex w-64 shrink-0 flex-col gap-6 border-r border-border/80 bg-surface/90 backdrop-blur-xl p-4 min-h-screen">
      <Link href="/" className="px-2 py-1">
        <Logo size={34} />
      </Link>

      <nav className="flex flex-col gap-1.5 flex-1" aria-label="Workspace navigation">
        <div className="flex items-center justify-between px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-fg-muted">
          <span>Tenant Workspace</span>
          <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
        </div>

        {(persona === "tenant" || persona === "both") &&
          tenantLinks.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || (item.href !== "/" && pathname.startsWith(item.href));

            return (
              <Link
                key={`t-${item.href}`}
                href={item.href}
                className={`relative group flex items-center justify-between rounded-xl px-3 py-2.5 text-sm font-medium transition-all ${
                  active
                    ? "text-white bg-blue-600/15 border border-blue-500/30 shadow-sm shadow-blue-500/10"
                    : "text-fg-muted hover:text-fg-strong hover:bg-surface2/60 border border-transparent"
                }`}
              >
                {active && (
                  <motion.div
                    layoutId="activePill"
                    className="absolute left-0 top-2 bottom-2 w-1 rounded-r-full bg-gradient-to-b from-blue-400 to-cyan-400"
                    transition={{ type: "spring", stiffness: 350, damping: 30 }}
                  />
                )}
                <div className="flex items-center gap-3">
                  <div
                    className={`flex items-center justify-center w-7 h-7 rounded-lg transition-colors ${
                      active ? "bg-blue-500/20 text-cyan-300" : "bg-surface2 text-fg-muted group-hover:text-fg-strong"
                    }`}
                  >
                    <Icon className="w-4 h-4" />
                  </div>
                  <span>{item.label}</span>
                </div>

                {item.badge && (
                  <span
                    className={`rounded-full px-1.5 py-0.5 text-[9px] font-semibold tracking-wide ${
                      active ? "bg-cyan-500/20 text-cyan-300 border border-cyan-500/30" : "bg-surface3 text-fg-muted"
                    }`}
                  >
                    {item.badge}
                  </span>
                )}
              </Link>
            );
          })}

        {(persona === "admin" || persona === "both") && (
          <div className="mt-4 pt-3 border-t border-border/60">
            <p className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-wider text-fg-muted">
              Platform Administration
            </p>
            {adminLinks.map((item) => {
              const Icon = item.icon;
              const active = pathname === item.href || (item.href !== "/" && pathname.startsWith(item.href));

              return (
                <Link
                  key={`a-${item.href}`}
                  href={item.href}
                  className={`flex items-center justify-between rounded-xl px-3 py-2.5 text-sm font-medium transition-all ${
                    active
                      ? "text-white bg-purple-600/15 border border-purple-500/30 shadow-sm shadow-purple-500/10"
                      : "text-fg-muted hover:text-fg-strong hover:bg-surface2/60 border border-transparent"
                  }`}
                >
                  <div className="flex items-center gap-3">
                    <div
                      className={`flex items-center justify-center w-7 h-7 rounded-lg transition-colors ${
                        active ? "bg-purple-500/20 text-purple-300" : "bg-surface2 text-fg-muted group-hover:text-fg-strong"
                      }`}
                    >
                      <Icon className="w-4 h-4" />
                    </div>
                    <span>{item.label}</span>
                  </div>
                  <ChevronRight className="w-3.5 h-3.5 opacity-40 group-hover:opacity-100 transition-opacity" />
                </Link>
              );
            })}
          </div>
        )}
      </nav>

      {/* Edge Gateway Status Widget */}
      <div className="rounded-xl border border-border/80 bg-surface2/70 p-3 text-xs space-y-2">
        <div className="flex items-center justify-between font-semibold text-fg-strong">
          <span className="flex items-center gap-1.5">
            <Activity className="w-3.5 h-3.5 text-cyan-400" />
            .NET 8 Gateway Edge
          </span>
          <span className="inline-block h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
        </div>
        <div className="grid grid-cols-2 gap-2 text-[10px] text-fg-muted pt-1 border-t border-border/50">
          <div>
            <span className="block text-fg-muted">Latency</span>
            <span className="font-mono text-cyan-400 font-semibold">0.8 ms</span>
          </div>
          <div>
            <span className="block text-fg-muted">Media WS</span>
            <span className="font-mono text-emerald-400 font-semibold">20ms Frame</span>
          </div>
        </div>
      </div>

      <div className="border-t border-border/70 pt-3 px-2 flex items-center justify-between">
        <Link
          href="/auth/login"
          className="flex items-center gap-2 text-xs font-medium text-fg-muted hover:text-fg-strong transition-colors"
        >
          <LogOut className="w-3.5 h-3.5" />
          Switch tenant / Sign out
        </Link>
        <span className="text-[10px] text-fg-muted font-mono">v3.0.0</span>
      </div>
    </aside>
  );
}
