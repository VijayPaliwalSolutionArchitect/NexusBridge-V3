"""
seeded_corpus.py — deterministic fixture corpus for SIMULATE mode + evals gate.
Owner: SHIVAM ITCS · Doctrine: tests must be reproducible; the sim mode must
demo real feature behavior (F2/F3/F5) without any external service.

Every document/record carries:
  - tenant_id     (hard isolation: tenant-1 corpus vs tenant-2 corpus)
  - type          sharepoint | onedrive | dataverse
  - acl           list of user/group ids allowed to SEE it ("*" = tenant-wide)
  - scope         gov scopes used by My Documents layer visibility (PRD §4.2)

GOLDEN_QUERIES feed the evals gate (PRD §10.1): expected doc ids per query.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class SourceDoc:
    """One indexed document or Dataverse record in the seeded corpus."""

    id: str
    tenant_id: str
    title: str
    type: str               # sharepoint | onedrive | dataverse
    url: str
    text: str               # chunk/body used for BM25 + embedding + excerpt
    acl: tuple[str, ...] = ("*",)
    scope: str = "finance"
    extra: dict = field(default_factory=dict)  # stage,priority,amount for records


# ---------------------------------------------------------------------------
# GOLDEN corpus — Tenant 1 (the demo tenant)
# ---------------------------------------------------------------------------

TENANT1_DOCS: list[SourceDoc] = [
    SourceDoc(
        id="d1", tenant_id="tenant-1", title="Q3_2025_Forecast.xlsx", type="sharepoint",
        url="https://contoso.sharepoint.com/sites/finance/Quarterly%20Forecasts/Q3_2025_Forecast.xlsx",
        text=(
            "Q3 2025 revenue forecast: net new revenue $2.4M, 18% growth quarter over quarter. "
            "Services line contributes 40% of total revenue, Products 35%, Support 25%. "
            "Gross margin holds at 61%. Top risk: delayed renewals in EMEA."
        ),
        scope="finance",
    ),
    SourceDoc(
        id="d2", tenant_id="tenant-1", title="Onboarding_Playbook.docx", type="onedrive",
        url="https://contoso-my.sharepoint.com/personal/alice/Onboarding_Playbook.docx",
        text=(
            "New hire onboarding playbook: day one access requests, IT provisioning workflow, "
            "manager check-ins at 30/60/90 days, and the mandatory compliance training deadline "
            "of 14 business days after start."
        ),
        scope="hr",
    ),
    SourceDoc(
        id="d3", tenant_id="tenant-1", title="Contoso_Deal_Master.xlsx", type="sharepoint",
        url="https://contoso.sharepoint.com/sites/sales/Deal%20Master/Contoso_Deal_Master.xlsx",
        text=(
            "Open opportunities: Apex Manufacturing $450,000 stage Proposal probability 60%; "
            "Northwind Retail $950,000 stage Negotiation probability 75%; Brightline Logistics "
            "$180,000 stage Discovery probability 30%. Total open pipeline $2.05M."
        ),
        acl=("sales", "dept-sales"), scope="sales",
    ),
    SourceDoc(
        id="d4", tenant_id="tenant-1", title="Product_Roadmap_2026.pptx", type="sharepoint",
        url="https://contoso.sharepoint.com/sites/strategy/Roadmaps/Product_Roadmap_2026.pptx",
        text=(
            "2026 product roadmap: AI Copilot GA in Q1, mobile SDK 2.0 in Q2, EMEA data residency "
            "support in Q3, partner marketplace launch in Q4. Investment focus: reliability and "
            "self-serve onboarding."
        ),
        scope="strategy",
    ),
    SourceDoc(
        id="d5", tenant_id="tenant-1", title="Support_Incident_Runbook.pdf", type="onedrive",
        url="https://contoso-my.sharepoint.com/personal/support/Support_Incident_Runbook.pdf",
        text=(
            "Incident runbook: severity definitions, escalation matrix, SLA targets (P1 4 hours, "
            "P2 24 hours), communication templates, and post-incident review requirements. "
            "Production outages must page the on-call engineer within 15 minutes."
        ),
        acl=("support", "dept-support"), scope="support",
    ),
    SourceDoc(
        id="d6", tenant_id="tenant-1", title="Security_Policy.docx", type="sharepoint",
        url="https://contoso.sharepoint.com/sites/security/Policies/Security_Policy.docx",
        text=(
            "Information security policy: role-based access control is mandatory, MFA enforced for "
            "all staff, PHI-adjacent data classified at minimum 'Restricted', breach notification "
            "within 72 hours, annual access review for every system owner."
        ),
        acl=("security",), scope="security",
    ),
    SourceDoc(
        id="d7", tenant_id="tenant-1", title="Annual_Report_2024.pdf", type="onedrive",
        url="https://contoso-my.sharepoint.com/personal/alice/Annual_Report_2024.pdf",
        text=(
            "2024 annual report: revenue $38.4M, 240 employees, 1,900 customers, 98% retention. "
            "Expanded to India operations with the Bengaluru delivery center (120 engineers)."
        ),
        scope="finance",
    ),
    # ---- Dataverse records (D365) -------------------------------------------
    SourceDoc(
        id="opp-1", tenant_id="tenant-1", title="Opportunity: Apex Manufacturing", type="dataverse",
        url="https://contoso.crm.dynamics.com/opportunities/opp-1",
        text=(
            "Opportunity Apex Manufacturing: amount $450,000, stage Proposal, win probability 60%, "
            "owner sarah@contoso.com, close date Dec 15 2025, pipeline Q3 forecast contribution $270,000."
        ),
        acl=("sales", "dept-sales"), scope="sales",
        extra={"table": "opportunity", "amount": 450000, "stage": "Proposal", "probability": 0.60},
    ),
    SourceDoc(
        id="opp-2", tenant_id="tenant-1", title="Opportunity: Northwind Retail", type="dataverse",
        url="https://contoso.crm.dynamics.com/opportunities/opp-2",
        text=(
            "Opportunity Northwind Retail: amount $950,000, stage Negotiation, win probability 75%, "
            "owner vijay@contoso.com, close date Jan 31 2026, upsell candidate for partner marketplace."
        ),
        acl=("sales", "dept-sales"), scope="sales",
        extra={"table": "opportunity", "amount": 950000, "stage": "Negotiation", "probability": 0.75},
    ),
    SourceDoc(
        id="case-1", tenant_id="tenant-1", title="Case SR-2025-0142: Production API outage", type="dataverse",
        url="https://contoso.crm.dynamics.com/cases/case-1",
        text=(
            "Case SR-2025-0142: production API outage started Nov 12, severity High, status Active, "
            "owner support-team, SLA due Nov 13. Root cause investigation points to the API gateway "
            "certificate expiry. Escalation per Support_Incident_Runbook."
        ),
        acl=("support", "dept-support"), scope="support",
        extra={"table": "incident", "priority": "High", "status": "Active", "severity": 1},
    ),
    SourceDoc(
        id="case-2", tenant_id="tenant-1", title="Case SR-2025-0148: Licensing question", type="dataverse",
        url="https://contoso.crm.dynamics.com/cases/case-2",
        text=(
            "Case SR-2025-0148: licensing question regarding seat-based pricing and O365 adoption issues, "
            "resolved Nov 8 with standard answer from the licensing FAQ. No escalation needed."
        ),
        acl=("support", "dept-support"), scope="support",
        extra={"table": "incident", "priority": "Low", "status": "Resolved"},
    ),
    SourceDoc(
        id="lead-1", tenant_id="tenant-1", title="Lead: Brightline Logistics", type="dataverse",
        url="https://contoso.crm.dynamics.com/leads/lead-1",
        text=(
            "Lead Brightline Logistics: source Gartner referral, interest in AI Copilot workspace, "
            "estimated value $180,000, qualified lead assigned to sales team, next step discovery call."
        ),
        acl=("sales", "dept-sales"), scope="sales",
        extra={"table": "lead", "status": "Qualified", "estimated_value": 180000},
    ),
]

# ---------------------------------------------------------------------------
# Tenant 2 — isolation fixture (PRD §10.5: tenant A must NEVER see tenant B)
# ---------------------------------------------------------------------------

TENANT2_DOCS: list[SourceDoc] = [
    SourceDoc(
        id="t2-d1", tenant_id="tenant-2", title="Zeta_Corp_Playbook.docx", type="sharepoint",
        url="https://zeta.sharepoint.com/sites/sales/Playbook.docx",
        text="Zeta Corp internal sales playbook: competitive pricing strategy and win themes.",
        scope="sales",
    ),
    SourceDoc(
        id="t2-opp1", tenant_id="tenant-2", title="Opportunity: Zeta Mega Deal", type="dataverse",
        url="https://zeta.crm.dynamics.com/opportunities/t2-opp1",
        text="Zeta Corp opportunity $12,000,000 stage Negotiation — flag this never leaves the tenant.",
        extra={"table": "opportunity", "amount": 12000000},
    ),
]

# ---------------------------------------------------------------------------
# Golden queries for the evals gate (PRD §10.1 recall/mrr)
# ---------------------------------------------------------------------------

GOLDEN_QUERIES: list[dict] = [
    {"query": "where is the q3 forecast doc", "expected": {"d1"}},
    {"query": "q3 revenue forecast", "expected": {"d1"}},
    {"query": "what is the revenue forecast for q3", "expected": {"d1"}},
    {"query": "onboarding playbook new hire steps", "expected": {"d2"}},
    {"query": "deal sizes for apex manufacturing", "expected": {"d3", "opp-1"}},
    {"query": "product roadmap for 2026", "expected": {"d4"}},
    {"query": "incident runbook escalation SLA", "expected": {"d5", "case-1"}},
    {"query": "security policy mfa access review", "expected": {"d6"}},
    {"query": "annual report revenue employees", "expected": {"d7"}},
    {"query": "northwind retail opportunity stage", "expected": {"opp-2", "d3"}},
    {"query": "brightline logistics lead status", "expected": {"lead-1", "d3"}},
    {"query": "o365 adoption issues", "expected": {"case-2"}},
    {"query": "open deal sizes", "expected": {"d3", "opp-1"}},
]

ALL_DOCS: dict[str, SourceDoc] = {d.id: d for d in [*TENANT1_DOCS, *TENANT2_DOCS]}


def tenant_docs(tenant_id: str) -> list[SourceDoc]:
    """All seeded docs for one tenant (connectors + sim + tests share this)."""
    return [d for d in ALL_DOCS.values() if d.tenant_id == tenant_id]


def gold_docs_for(query: str, tenant_id: str = "tenant-1") -> set[str]:
    """Expected hit ids for a golden query (tenant-scoped, PRD §10.1)."""
    norm = " ".join(query.lower().split())
    for g in GOLDEN_QUERIES:
        g_norm = " ".join(g["query"].lower().split())
        if g_norm in norm or norm in g_norm:
            return {x for x in g["expected"] if ALL_DOCS[x].tenant_id == tenant_id}
    return set()
