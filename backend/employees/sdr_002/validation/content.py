"""Content validator: prohibited-phrase regex + new_value_point enforcement."""

from __future__ import annotations

import re
from typing import Any

# Phrases that indicate non-personalised or generic outreach (Principle VII/IX)
_PROHIBITED_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\bi hope this (email|message) finds you well\b", re.IGNORECASE),
    re.compile(r"\bI'm reaching out to (introduce|tell you about)\b", re.IGNORECASE),
    re.compile(r"\bwe (help|work with) (companies|businesses) like yours\b", re.IGNORECASE),
    re.compile(r"\bjust wanted to (touch base|follow up)\b", re.IGNORECASE),
    re.compile(r"\bcircle back\b", re.IGNORECASE),
    re.compile(r"\bsynergy\b", re.IGNORECASE),
    re.compile(r"\bbest-in-class\b", re.IGNORECASE),
    re.compile(r"\bgame.?changer\b", re.IGNORECASE),
    re.compile(r"\bworld.?class solution\b", re.IGNORECASE),
    re.compile(r"\bunlock your (full )?potential\b", re.IGNORECASE),
]

_FOLLOWUP_TYPES = {"email_followup_1", "email_followup_2", "email_breakup"}


class ContentValidationError(ValueError):
    pass


def _flatten_text(content: dict[str, Any]) -> str:
    """Extract all string values from a content dict into a single text blob."""
    parts: list[str] = []
    for v in content.values():
        if isinstance(v, str):
            parts.append(v)
        elif isinstance(v, list):
            parts.extend(item for item in v if isinstance(item, str))
    return " ".join(parts)


def _check_prohibited(text: str) -> list[str]:
    return [p.pattern for p in _PROHIBITED_PATTERNS if p.search(text)]


def validate(message_type: str, content: dict[str, Any]) -> None:
    """Raise ContentValidationError if content contains prohibited phrases or
    violates follow-up distinctiveness rules (Principle X)."""
    text = _flatten_text(content)

    violations = _check_prohibited(text)
    if violations:
        raise ContentValidationError(
            f"Prohibited phrase(s) detected in {message_type!r}: {violations}"
        )

    if message_type in _FOLLOWUP_TYPES:
        nvp = content.get("new_value_point", "")
        if not isinstance(nvp, str) or not nvp.strip():
            raise ContentValidationError(
                f"{message_type!r} requires a non-empty new_value_point (Principle X)"
            )

    if message_type in ("linkedin_connection", "linkedin_followup"):
        body = content.get("message_body", "")
        if isinstance(body, str) and len(body) > 300:
            raise ContentValidationError(
                f"LinkedIn message exceeds 300-character limit: {len(body)} chars"
            )
