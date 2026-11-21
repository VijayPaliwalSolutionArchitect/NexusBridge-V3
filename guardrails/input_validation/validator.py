"""guardrails.input_validation.validator — bounds and character sanity checks."""

from __future__ import annotations
import re
from guardrails.core import Action, Decision, log_guardrail

class InputValidator:
    def __init__(self, max_length: int = 4000):
        self.max_length = max_length
        # Deny NULL bytes and dangerous non-printable control chars except tabs/newlines
        self._bad_chars_re = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]")

    def check(self, text: Any) -> Decision:
        if text is None:
            d = Decision(Action.BLOCK, "Payload is None")
            log_guardrail("InputValidator", d)
            return d

        if not isinstance(text, str):
            d = Decision(Action.BLOCK, f"Payload must be string, got {type(text).__name__}")
            log_guardrail("InputValidator", d)
            return d

        stripped = text.strip()
        if not stripped:
            d = Decision(Action.BLOCK, "Payload cannot be empty or pure whitespace")
            log_guardrail("InputValidator", d)
            return d

        if len(text) > self.max_length:
            d = Decision(Action.BLOCK, f"Payload length ({len(text)}) exceeds limit ({self.max_length})")
            log_guardrail("InputValidator", d, f"len={len(text)}")
            return d

        if self._bad_chars_re.search(text):
            d = Decision(Action.BLOCK, "Payload contains unprintable control characters or null bytes")
            log_guardrail("InputValidator", d)
            return d

        return Decision(Action.ALLOW, "Input validated successfully")
