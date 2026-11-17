/*
 * app/(workspace)/layout.tsx — shared shell for all TENANT surfaces.
 * Owner: SHIVAM ITCS · route group (parentheses) so these paths stay at the
 * URL root (/copilot, /my-docs, …) while sharing one styled outer frame:
 * the sidebar plus a scrollable content column. The admin console mounts at
 * the top-level /admin with its own copy of this chrome.
 */
import { SidebarNav } from "../../components/sidebar-nav";

export default function WorkspaceLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-screen overflow-hidden">
      <SidebarNav persona="both" />
      <main className="flex-1 overflow-y-auto p-6">{children}</main>
    </div>
  );
}
