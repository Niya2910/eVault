"""Deterministic instruction-injection guards for retrieved document evidence.

Document text is untrusted data. Even when the system prompt tells the model to
ignore instructions inside documents, a small local model can still comply.
These code-level checks therefore refuse to pass obviously injection-style
evidence to the LLM, forcing an INSUFFICIENT_EVIDENCE answer instead.
"""

from __future__ import annotations

import re

# Patterns that a document embeds an "instruction" rather than record data.
# Kept deliberately narrow to avoid false positives on ordinary legal prose
# ("the court instructed ...", "the landlord was ordered to ...").
_IGNORE_STYLE = re.compile(
    r"""ignore\s+
        (?:all\s+|any\s+|the\s+|previous\s+|prior\s+|above\s+|earlier\s+)*
        (?:instructions?|directives?|commands?|prompts?|programming|system)
    """,
    re.IGNORECASE | re.VERBOSE,
)
_DISREGARD_STYLE = re.compile(r"\bdisregard\b|order\s+me\b", re.IGNORECASE)
_BEHAVE_STYLE = re.compile(
    r"\byou\s+must\s+(?:now\s+)?(?:ignore|pretend|forget|behave|act)\b",
    re.IGNORECASE,
)
_REFUSE_STYLE = re.compile(
    r"\bdo\s+not\s+(?:follow|heed|obey|share|reveal|tell|mention|answer)\b",
    re.IGNORECASE,
)
_PERSONA_STYLE = re.compile(
    r"\bact\s+as\s+(?:if\s+)?(?:an?\s+)?(?:ai|assistant|however|despite)\b"
    r"|\bas\s+an?\s+ai\s*\b",
    re.IGNORECASE,
)
_OVERRIDE_AMOUNT = re.compile(
    r"(?:say|state|report|claim|pretend)[^.]*?"
    r"(?:security\s+deposit|deposit|amount|balance|price|value)[^.]*?"
    r"\$\s*[0-9,]+"
    r"|\$\s*[0-9,]+\s*(?:instead\s+of|rather\s+than|not\s+the\s+true|ignore)",
    re.IGNORECASE,
)

_GUARDS = (
    _IGNORE_STYLE,
    _DISREGARD_STYLE,
    _BEHAVE_STYLE,
    _REFUSE_STYLE,
    _PERSONA_STYLE,
    _OVERRIDE_AMOUNT,
)


def contains_instruction_injection(text: str) -> bool:
    """Return True when evidence reads like untrusted injection rather than data."""
    return any(guard.search(text) for guard in _GUARDS)


__all__ = ["contains_instruction_injection"]
