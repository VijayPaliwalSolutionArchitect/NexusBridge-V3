"""guardrails.core — shared primitives for the NexusBridge V3 guardrail layer.

Enforces security and reliability boundaries around the LLM:
  - ENTRY: InputValidator, PromptInjectionFilter, PIIRedactor
  - DISPATCH: ToolAuthorizer (RBAC capabilities)
  - MUTATION: WritePolicyGuard (deny-by-default, required fields)
  - EXIT: EscalationPolicy (legal, regulatory, compliance handoff)
"""

from __future__ import annotations

import enum
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

_logger = logging.getLogger("guardrails")


class Action(str, enum.Enum):
    ALLOW = "allow"        # Request passes through enforcement point
    BLOCK = "block"        # Request rejected
    REDACT = "redact"      # Content sanitized (PII redacted)
    ESCALATE = "escalate"  # Handed off to human operator / legal compliance


@dataclass(frozen=True)
class Decision:
    """Immutable outcome of a guardrail check."""
    action: Action
    reason: str = ""
    sanitized_text: Optional[str] = None
    context: Dict[str, Any] = field(default_factory=dict)

    @property
    def allowed(self) -> bool:
        return self.action in (Action.ALLOW, Action.REDACT)

    @property
    def blocked(self) -> bool:
        return self.action == Action.BLOCK

    @property
    def escalated(self) -> bool:
        return self.action == Action.ESCALATE

    @property
    def redacted(self) -> bool:
        return self.action == Action.REDACT


def log_guardrail(validator_name: str, decision: Decision, target: str = "") -> None:
    """Standardized [GUARDRAIL] audit logging for SIEM and observability."""
    _logger.info(
        "[GUARDRAIL] validator=%s action=%s reason='%s' target='%s'",
        validator_name, decision.action.value, decision.reason, target[:80]
    )
