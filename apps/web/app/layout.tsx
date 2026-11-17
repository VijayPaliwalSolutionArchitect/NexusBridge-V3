/*
 * app/layout.tsx — the single Next.js App-Router root layout.
 * Owner: SHIVAM ITCS · serves BOTH the tenant UI and the admin console from one
 * artifact (per deploy/Dockerfile.web and the PRD). Each page decides its own
 * chrome: tenant pages render <SidebarNav persona="both"> (Copilot workspace +
 * a link to admin), the landing page is chrome-free.
 */
import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "NexusBridge V2 · M365 & D365 AI Copilot Workspace",
    template: "%s · NexusBridge V2",
  },
  description:
    "SHIVAM ITCS NexusBridge V2 — the M365 & D365 AI Copilot Workspace. " +
    "Scoped document grounding, governed write actions, and a tenant/admin console.",
};

export const viewport: Viewport = {
  themeColor: "#151820",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="bg-surface text-fg-strong">{children}</body>
    </html>
  );
}
