"""guardrails.tool_authorization.validator — RBAC tool invocation capabilities."""

from __future__ import annotations
from typing import Set, Dict
from guardrails.core import Action, Decision, log_guardrail

class ToolAuthorizer:
    # Role-based capabilities matrix
    PERSONA_CAPABILITIES: Dict[str, Set[str]] = {
        "reader": {"search_hybrid_corpus", "get_document", "list_saved_queries"},
        "sales": {"search_hybrid_corpus", "get_document", "list_saved_queries", "propose_lead_update", "create_lead"},
        "manager": {"search_hybrid_corpus", "get_document", "list_saved_queries", "propose_lead_update", "create_lead", "approve_mutation", "deny_mutation"},
        "admin": {"*"},
        "sysadmin": {"*"},
    }

    def check(self, persona: str, tool_name: str) -> Decision:
        caps = self.PERSONA_CAPABILITIES.get(persona.lower(), set())
        if "*" in caps or tool_name in caps:
            return Decision(Action.ALLOW, f"Persona '{persona}' authorized for tool '{tool_name}'")

        d = Decision(Action.BLOCK, f"Persona '{persona}' lacks capability for tool '{tool_name}'")
        log_guardrail("ToolAuthorizer", d, f"persona={persona}, tool={tool_name}")
        return d
