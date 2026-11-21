"""guardrails.write_policies.validator — Dataverse mutation constraints."""

from __future__ import annotations
from typing import Any, Dict
from guardrails.core import Action, Decision, log_guardrail

class WritePolicyGuard:
    ALLOWED_STATUSES = {"Open - Not Contacted", "Contacted", "Qualified", "Disqualified"}

    def check(self, entity: str, changes: Dict[str, Any]) -> Decision:
        if not entity or not isinstance(entity, str):
            d = Decision(Action.BLOCK, "Entity type must be specified")
            log_guardrail("WritePolicyGuard", d)
            return d

        if not changes or not isinstance(changes, dict):
            d = Decision(Action.BLOCK, "Proposed mutation contains no field changes")
            log_guardrail("WritePolicyGuard", d)
            return d

        # Validate lead status transitions
        if entity.lower() == "lead" and "status" in changes:
            proposed_status = str(changes["status"])
            if proposed_status not in self.ALLOWED_STATUSES:
                d = Decision(Action.BLOCK, f"Status '{proposed_status}' is not a valid Dataverse lead status")
                log_guardrail("WritePolicyGuard", d)
                return d

        # Validate estimated revenue positive numbers
        if "revenue" in changes:
            rev = changes["revenue"]
            if not isinstance(rev, (int, float)) or rev < 0:
                d = Decision(Action.BLOCK, "Revenue must be a non-negative number")
                log_guardrail("WritePolicyGuard", d)
                return d

        return Decision(Action.ALLOW, "Write policy satisfied (pending approval)")
