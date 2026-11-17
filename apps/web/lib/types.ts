/*
 * lib/types.ts — wire types mirroring services/api/app/schemas.py (Pydantic v2).
 * Owner: SHIVAM ITCS · Doctrine: these types ARE the contract. Every field name,
 * Optional flag and default here matches the backend schema 1:1 so a page that
 * compiles is a page whose payloads the API accepts. When the backend evolves,
 * update THIS file first and the strict compiler (tsconfig "strict") will flag
 * every page that drifted.
 *
 * One deliberate asymmetry: the admin surfaces return several bare dicts
 * (llm-registry, approval-config). Those are typed as explicit interfaces below
 * so the UI still gets IntelliSense without abusing `any`.
 */

/* ------------------------- Copilot (F1–F7) ------------------------------ */

export type SourceKind = "document" | "list" | "record" | "web";
export type SourceBackend = "sharepoint" | "onedrive" | "dataverse";

/** One cited source card rendered in the Sources rail. `id` doubles as the
 * click-through anchor and per-claim grounding key. */
export interface SourceCard {
  id: string;
  title: string;
  kind: SourceKind;
  source: SourceBackend;
  snippet?: string;
  url?: string;
  scope?: string;
  relevance?: number;
  evidence?: string[];
}

export interface TraceStep {
  name: string;
  duration_ms: number;
  detail?: Record<string, unknown>;
}

/** PRD F7 — every answer carries cost + trace, visibly. */
export interface AnswerFooter {
  model: string;
  tokens_in?: number;
  tokens_out?: number;
  cost_usd?: number;
  trace_id?: string;
  retrieval_ms?: number;
  total_ms?: number;
  policy?: string;
  steps?: TraceStep[];
}

export interface Citation {
  index: number;
  card: SourceCard;
}

export interface ChatRequest {
  message: string;
  persona?: string;
  use_cache?: boolean;
  scopes?: string[];
}

export interface ChatResponse {
  answer: string;
  citations?: Citation[];
  claims?: Array<Record<string, unknown>>;
  footer: AnswerFooter;
}

/* ------------------------------- My Docs (F2) --------------------------- */

export type DocVisibility = "indexed" | "out-of-scope" | "permission-denied";

export interface MyDoc {
  id: string;
  title: string;
  source: SourceBackend;
  scope: string;
  url?: string;
  kind?: SourceKind;
  indexed: boolean;
  snippet?: string;
  relevance?: number;
  /** client-computed visibility badge, NOT sent by the API — derived here
   * from indexed + scope/ACL filter state (see my-docs page). */
  visibility?: DocVisibility;
}

export interface MyDocsResponse {
  query: string;
  tenant_id: string;
  docs: MyDoc[];
}

/* --------------------------- Saved queries + digests -------------------- */

export interface SavedQuery {
  id: string;
  label: string;
  query: string;
  persona?: string;
  schedule?: string;
  enabled?: boolean;
  last_run_at?: number | null;
  created_at?: number;
}

export interface SavedQueryIn {
  label: string;
  query: string;
  persona?: string;
  schedule?: string;
  enabled?: boolean;
}

/* ----------------------------- Approvals (F4) --------------------------- */

export type ApprovalStatus = "pending" | "approved" | "denied" | "expired";

export interface ApprovalDiff {
  [field: string]: { before: unknown; after: unknown };
}

export interface Approval {
  approval_id: string;
  tenant_id: string;
  actor: string;
  actor_persona: string;
  tool: string;
  table: string;
  record_id: string;
  diff: ApprovalDiff;
  rationale?: string;
  status: ApprovalStatus;
  created_at: number;
  decided_at?: number | null;
  decided_by?: string;
  n8n_workflow?: string;
}

export interface ApprovalDecision {
  status: "approved" | "denied";
  approval_id: string;
  mutation?: boolean;
  reason?: string;
  [k: string]: unknown;
}

/* ----------------------------- Governance ------------------------------- */

export interface Governance {
  tenant_id: string;
  write_tools_per_role: Record<string, string[]>;
  scopes_per_role: Record<string, string[]>;
  approval_threshold_usd: number;
  auto_approve: boolean;
  audit_export_enabled: boolean;
}

export interface AuditExport {
  tenant_id: string;
  policy: Record<string, unknown>;
  pending_approvals: number;
  exported_at: string;
}

/* ------------------------------- Admin --------------------------------- */

export interface Tenant {
  id: string;
  name: string;
  domain: string;
  ms_entra_tenant_id: string;
  created_at: number;
}

export interface AppRegistration {
  id: string;
  tenant_id: string;
  app_name: string;
  client_id: string;
  allowed_scopes: string[];
  enabled: boolean;
}

export interface Connector {
  id: string;
  tenant_id: string;
  source: SourceBackend;
  driver: string;
  enabled: boolean;
  scopes: string[];
  last_sync_at?: number | null;
  status?: string;
  error?: string;
}

export interface IndexStatus {
  id: string;
  tenant_id: string;
  source: SourceBackend;
  doc_count: number;
  chunk_count: number;
  last_sync_at?: number | null;
  embedding_backend?: string;
  freshness_s: number;
}

export interface LlmModel {
  id: string;
  name: string;
  kind: string; // chat | tool | cheap
  cost_per_1k_in: number;
  cost_per_1k_out: number;
  orders: Record<string, number>;
  monthly_budget_cap_usd?: number;
  hard_cap_usd?: number;
  fallback?: string;
  admin_override?: boolean;
}

export interface LlmPool {
  name: string;
  models: string[];
}

/** GET /v1/admin/llm-registry — a dict in the API; typed here for the UI. */
export interface LlmRegistry {
  pools: LlmPool[];
  overrides: Record<string, string>;
  models: LlmModel[];
  simulate: boolean;
}

export interface PermissionsRow {
  role: string;
  scopes: string[];
  write_tools: string[];
  approver?: string;
  groups?: string[];
  [k: string]: unknown;
}

export interface PermissionsMatrix {
  tenant_id: string;
  rows: PermissionsRow[];
}

export interface UsageByModel {
  cost_usd: number;
  requests: number;
  tokens: number;
}

export interface UsageAggregate {
  tenant_id: string;
  total_cost_usd: number;
  requests: number;
  by_model: Record<string, UsageByModel>;
  period_days: number;
}

export interface ApprovalConfig {
  approval_threshold_usd: number;
  auto_approve: boolean;
  audit_export_enabled: boolean;
  write_tools_per_role: Record<string, string[]>;
  scopes_per_role: Record<string, string[]>;
}

/* -------------------------------- SSO ---------------------------------- */

export interface AuthUser {
  uid: string;
  email: string;
  name: string;
  tenant_id?: string;
}

export interface LoginDescriptor {
  mode: "simulate" | "entra";
  demo?: boolean;
  next?: string;
  authorize_url?: string;
  user?: AuthUser;
}

export interface CallbackResult {
  demo?: boolean;
  user: AuthUser;
  session_cookie?: string;
  next?: string;
}

export interface MeResponse {
  authenticated: boolean;
  user: AuthUser;
  persona: string;
  simulate: boolean;
}
