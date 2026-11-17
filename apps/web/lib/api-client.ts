/*
 * lib/api-client.ts — typed fetch wrapper for the NexusBridge API.
 * Owner: SHIVAM ITCS · Doctrine: zero server runtime, plain fetch. There is no
 * react-query — pages own their local state and call these typed helpers. Two
 * non-obvious SIMULATE behaviors are centralized here so pages never sprinkle
 * auth glue:
 *
 *   1. Auto-auth: in SIMULATE the backend's get_current_user dependency is happy
 *      with the default X-Nexus-* headers (tenant/user/persona). We still send
 *      them on EVERY request so the SAME code path works verbatim for a real
 *      SSO token exchange later (a prod wrapper swaps these headers for a real
 *      bearer token). NEVER hard-code a credential here.
 *
 *   2. Error surfacing: a non-2xx is thrown as ApiError{status, detail} so a
 *      page can show the human-friendly `detail` the FastAPI router provided
 *      (e.g. "approval is already denied", "insufficient persona …") instead of
 *      a bare 500.
 *
 * In SIMULATE we also attach a demo bearer-ish handle when present (the session
 * cookie /v1/auth/login mints) so the SSO round-trip is exercised end-to-end.
 */

import type {
  AppRegistration, Approval, ApprovalDecision, ApprovalConfig, AuditExport,
  CallbackResult, ChatRequest, ChatResponse, Connector, Governance, IndexStatus,
  LlmRegistry, LoginDescriptor, MeResponse, MyDocsResponse, PermissionsMatrix,
  SavedQuery, SavedQueryIn, Tenant, UsageAggregate,
} from "@/lib/types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

export const SIMULATE =
  (process.env.NEXT_PUBLIC_SIMULATE || "1") !== "0";

/** Default demo principal — mirrors the backend's SIMULATE_PRINCIPAL (auth.py)
 * so local demos boot to a working tenant with zero setup. */
export const DEMO_HEADERS = {
  "X-Nexus-Tenant": "t_acme",
  "X-Nexus-User": "admin-001",
  "X-Nexus-Persona": "sysadmin",
} as const;

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/** In-browser demo session cookie created by /v1/auth/login in SIMULATE, if
 * any (kept in localStorage so refresh keeps the SSO claim visible). This is a
 * DEMO cookie value — not a real credential. */
function demoBearer(): string | null {
  if (typeof window === "undefined") return null;
  try { return window.localStorage.getItem("nexus_demo_cookie"); } catch { return null; }
}

async function request<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...DEMO_HEADERS,
    ...(init.headers as Record<string, string>),
  };
  const bearer = demoBearer();
  if (bearer && SIMULATE) {
    // Present the demo cookie as a Bearer handle so get_current_user's first
    // branch runs (parses + verifies against the sim provider). Harmless if
    // absent — the dep auto-auths anyway.
    headers["Authorization"] = `Bearer ${bearer}`;
  }
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      if (body && body.detail) detail = String(body.detail);
    } catch { /* non-JSON error body — keep statusText */ }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

const get = <T>(path: string) => request<T>(path);
const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: "POST", body: body ? JSON.stringify(body) : undefined });
const put = <T>(path: string, body: unknown) =>
  request<T>(path, { method: "PUT", body: JSON.stringify(body) });
const del = (path: string) => request<void>(path, { method: "DELETE" });

/* ------------------------------- SSO ------------------------------------ */

export const api = {
  /** Start dev-mode login (mints a demo session cookie in SIMULATE). */
  login: () => get<LoginDescriptor>("/v1/auth/login"),
  /** Complete the SSO round-trip with the mock code the sim provider grants. */
  callback: (code?: string, state?: string) =>
    get<CallbackResult>(`/v1/auth/callback?code=${encodeURIComponent(code || "demo")}&state=${encodeURIComponent(state || "st")}`),
  me: () => get<MeResponse>("/v1/auth/me"),
  logout: () => post<{ ok: boolean }>("/v1/auth/logout"),

  /* ------------------------------ Copilot ------------------------------ */
  chat: (body: ChatRequest) =>
    post<ChatResponse>("/v1/copilot/chat", body),

  /* ------------------------------- My Docs ----------------------------- */
  myDocs: (q: string, persona = "power-user") =>
    get<MyDocsResponse>(`/v1/documents?q=${encodeURIComponent(q)}&persona=${encodeURIComponent(persona)}`),

  /* --------------------------- Saved queries --------------------------- */
  listSaved: () => get<SavedQuery[]>("/v1/saved-queries"),
  createSaved: (body: SavedQueryIn) =>
    post<SavedQuery>("/v1/saved-queries", body),
  updateSaved: (id: string, body: SavedQueryIn) =>
    put<SavedQuery>(`/v1/saved-queries/${id}`, body),
  deleteSaved: (id: string) => del(`/v1/saved-queries/${id}`),

  /* ------------------------------ Approvals ---------------------------- */
  listApprovals: (status?: "pending" | "approved" | "denied" | "expired" | null) =>
    get<Approval[]>(`/v1/approvals${status ? `?status=${status}` : ""}`),
  approve: (id: string) =>
    post<ApprovalDecision>(`/v1/approvals/${id}/approve`),
  deny: (id: string) =>
    post<ApprovalDecision>(`/v1/approvals/${id}/deny`),

  /* ------------------------------ Governance --------------------------- */
  getGovernance: () => get<Governance>("/v1/governance"),
  putGovernance: (body: Partial<Governance>) =>
    put<Governance>("/v1/governance", body),
  exportAudit: () => post<AuditExport>("/v1/governance/audit/export"),

  /* -------------------------------- Admin ------------------------------ */
  listTenants: () => get<Tenant[]>("/v1/admin/tenants"),
  createTenant: (body: { name: string; domain: string; ms_entra_tenant_id: string }) =>
    post<Tenant>("/v1/admin/tenants", body),
  listApps: (tenantId: string) => get<AppRegistration[]>(`/v1/admin/tenants/${tenantId}/apps`),
  listConnectors: () => get<Connector[]>("/v1/admin/connectors"),
  updateConnector: (id: string, body: Record<string, unknown>) =>
    put<Connector>(`/v1/admin/connectors/${id}`, body),
  getLlmRegistry: () => get<LlmRegistry>("/v1/admin/llm-registry"),
  putLlmRegistry: (body: { order?: string[]; budgets?: Record<string, number> }) =>
    put<Record<string, unknown>>("/v1/admin/llm-registry", body),
  getIndexStatus: () =>
    get<{ tenant_id: string; connectors: IndexStatus[]; simulate: boolean }>("/v1/admin/index-status"),
  listTraces: (anomalyOnly = false) =>
    get</* eslint-disable-next-line */ any[]>(`/v1/admin/traces?anomaly_only=${anomalyOnly ? "true" : "false"}`),
  getPermissions: () => get<PermissionsMatrix>("/v1/admin/permissions"),
  getUsage: (days = 30) => get<UsageAggregate>(`/v1/admin/usage?days=${days}`),
  getApprovalConfig: () => get<ApprovalConfig>("/v1/admin/approval-config"),
  putApprovalConfig: (body: Partial<ApprovalConfig>) =>
    put<Record<string, unknown>>("/v1/admin/approval-config", body),
};
