"use client";
/*
 * components/sidebar-nav.tsx — app chrome navigation.
 * Owner: SHIVAM ITCS · the sidebar distinguishes TENANT surfaces (tenant
 * Copilot workspace: copilot / docs / saved queries / approvals / governance)
 * from the ADMIN console (/admin), matching the PRD's "one artifact, two
 * audiences". Uses next/link so navigation is client-side prefetched; active
 * state is derived from usePathname (no router event hacks).
 */
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Logo } from "./logo";

interface NavItem { href: string; icon: string; label: string; }

const tenantLinks: NavItem[] = [
  { href: "/copilot", label: "Copilot", icon: "◈" },
  { href: "/my-docs", label: "My Documents", icon: "▤" },
  { href: "/saved-queries", label: "Saved Queries & Digests", icon: "◫" },
  { href: "/approvals", label: "Write Approvals", icon: "✓" },
  { href: "/governance", label: "Governance", icon: "⚖" },
];

const adminLinks: NavItem[] = [
  { href: "/admin", label: "Admin Console", icon: "🛠" },
];

function NavLink({ href, icon, label }: { href: string; icon: string; label: string }) {
  const pathname = usePathname();
  const active = pathname === href || (href !== "/" && pathname.startsWith(href));
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      className={`flex items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-colors
        ${active
          ? "bg-brand/10 text-brand font-medium"
          : "text-fg-muted hover:bg-surface2 hover:text-fg-strong"}`}
    >
      <span className="w-4 text-center" aria-hidden>{icon}</span>
      {label}
    </Link>
  );
}

export function SidebarNav({ persona = "tenant" }: { persona?: "tenant" | "admin" | "both" }) {
  return (
    <aside className="flex w-60 shrink-0 flex-col gap-6 border-r border-border bg-surface p-4">
      <Link href="/" className="px-2"><Logo /></Link>

      <nav className="flex flex-col gap-1" aria-label="Workspace navigation">
        <p className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-fg-muted">
          Tenant Workspace
        </p>
        {(persona === "tenant" || persona === "both") &&
          tenantLinks.map((l) => (
            <NavLink key={`t-${l.href}`} href={l.href} icon={l.icon} label={l.label} />
          ))}

        {(persona === "admin" || persona === "both") && (
          <>
            <p className="px-3 pb-1 pt-4 text-[11px] font-semibold uppercase tracking-wider text-fg-muted">
              SHIVAM Console
            </p>
            {adminLinks.map((l) => (
              <NavLink key={`a-${l.href}`} href={l.href} icon={l.icon} label={l.label} />
            ))}
          </>
        )}
      </nav>

      <div className="mt-auto border-t border-border pt-4 px-3">
        <Link href="/auth/login" className="text-xs text-fg-muted hover:text-fg-strong">
          Sign out / switch tenant →
        </Link>
      </div>
    </aside>
  );
}
