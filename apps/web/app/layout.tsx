/*
 * app/layout.tsx — the single Next.js App-Router root layout.
 * Owner: Vijay Paliwal / SHIVAM ITCS · serves BOTH the tenant UI and the admin console
 * from one artifact. Dual-runtime architecture: .NET 8 Ingress Gateway + Python AI Core.
 */
import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "NexusBridge V3 · Enterprise AI Copilot & Voice Workspace",
    template: "%s · NexusBridge V3",
  },
  description:
    "NexusBridge V3 — Enterprise Dual-Runtime Copilot with .NET 8 Ingress Gateway, " +
    "Hybrid Cross-Source RAG (SharePoint + Dataverse), 5-Pool AI Budget Router, and Governed Approvals.",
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
