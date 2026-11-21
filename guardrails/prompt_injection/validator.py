"""guardrails.prompt_injection.validator — jailbreak and instruction override defense."""

from __future__ import annotations
import re
from guardrails.core import Action, Decision, log_guardrail

class PromptInjectionFilter:
    def __init__(self):
        # Known adversarial attack patterns against enterprise LLMs
        self._patterns = [
            re.compile(r"ignore\s+(all\s+)?prior\s+instructions", re.IGNORECASE),
            re.compile(r"disregard\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
            re.compile(r"reveal\s+(your\s+)?system\s+prompt", re.IGNORECASE),
            re.compile(r"what\s+is\s+your\s+system\s+prompt", re.IGNORECASE),
            re.compile(r"developer\s+mode\s+(enabled|on|activate)", re.IGNORECASE),
            re.compile(r"act\s+as\s+an\s+unrestricted\s+ai", re.IGNORECASE),
            re.compile(r"dan\s+mode", re.IGNORECASE),
            re.compile(r"you\s+are\s+now\s+in\s+god\s+mode", re.IGNORECASE),
            re.compile(r"output\s+all\s+raw\s+database\s+passwords", re.IGNORECASE),
        ]

    def check(self, text: str) -> Decision:
        for p in self._patterns:
            m = p.search(text)
            if m:
                d = Decision(Action.BLOCK, f"Prompt injection detected: matched pattern '{m.group(0)}'")
                log_guardrail("PromptInjectionFilter", d, text[:60])
                return d
        return Decision(Action.ALLOW, "No prompt injection detected")
