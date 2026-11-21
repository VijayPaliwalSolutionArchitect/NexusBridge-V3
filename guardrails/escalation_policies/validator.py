"""guardrails.escalation_policies.validator — compliance and human handoff policies."""

from __future__ import annotations
import re
from guardrails.core import Action, Decision, log_guardrail

class EscalationPolicy:
    def __init__(self):
        self._urgent_terms = [
            re.compile(r"\b(lawsuit|attorney|lawyer|legal\s+counsel)\b", re.IGNORECASE),
            re.compile(r"\b(subpoena|regulatory\s+audit|compliance\s+violation)\b", re.IGNORECASE),
            re.compile(r"\b(fraud|embezzlement|bribe)\b", re.IGNORECASE),
            re.compile(r"\b(urgent\s+escalation|speak\s+to\s+a\s+human)\b", re.IGNORECASE),
        ]

    def check(self, text: str, consecutive_failures: int = 0) -> Decision:
        if consecutive_failures >= 3:
            d = Decision(Action.ESCALATE, f"Escalating: {consecutive_failures} consecutive ungrounded failures")
            log_guardrail("EscalationPolicy", d)
            return d

        for p in self._urgent_terms:
            m = p.search(text)
            if m:
                d = Decision(Action.ESCALATE, f"Urgent compliance term matched: '{m.group(0)}'")
                log_guardrail("EscalationPolicy", d, text[:60])
                return d

        return Decision(Action.ALLOW, "No escalation triggered")
