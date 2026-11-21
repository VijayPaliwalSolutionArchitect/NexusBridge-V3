"""guardrails.pii_redaction.validator — sanitize sensitive personal data."""

from __future__ import annotations
import re
from guardrails.core import Action, Decision, log_guardrail

class PIIRedactor:
    def __init__(self):
        # US SSN: 123-45-6789
        self._ssn_re = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
        # Credit Cards: 16 digits, with optional spaces/dashes
        self._cc_re = re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b")
        # Phone: +1-xxx-xxx-xxxx or (xxx) xxx-xxxx
        self._phone_re = re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b")
        # Email: user@domain.com
        self._email_re = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
        # Aadhaar: 12 digits (Indian ID)
        self._aadhaar_re = re.compile(r"\b\d{4}\s\d{4}\s\d{4}\b")

    def check(self, text: str) -> Decision:
        redacted = text
        changes = 0

        if self._ssn_re.search(redacted):
            redacted = self._ssn_re.sub("[REDACTED_SSN]", redacted)
            changes += 1

        if self._cc_re.search(redacted):
            redacted = self._cc_re.sub("[REDACTED_CARD]", redacted)
            changes += 1

        if self._aadhaar_re.search(redacted):
            redacted = self._aadhaar_re.sub("[REDACTED_AADHAAR]", redacted)
            changes += 1

        if self._email_re.search(redacted):
            redacted = self._email_re.sub("[REDACTED_EMAIL]", redacted)
            changes += 1

        if self._phone_re.search(redacted):
            redacted = self._phone_re.sub("[REDACTED_PHONE]", redacted)
            changes += 1

        if changes > 0:
            d = Decision(Action.REDACT, f"Redacted {changes} PII instances", sanitized_text=redacted)
            log_guardrail("PIIRedactor", d)
            return d

        return Decision(Action.ALLOW, "No PII detected", sanitized_text=text)
