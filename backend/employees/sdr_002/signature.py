"""Fixed sign-off appended to every outbound SDR-002 email.

Kept as a plain constant (not LLM-generated) so every email closes with the
exact same wording regardless of model output.
"""
from __future__ import annotations

import re

SENDER_NAME = "Abdul Hakeem"
SENDER_TITLE = "Full stack Ai engineer"
SIGNATURE_BLOCK = f"Best regards,\n{SENDER_NAME}\n{SENDER_TITLE}"

# A line that is purely a salutation (with optional trailing punctuation).
_SIGNOFF_LINE = re.compile(
    r"^(best regards|kind regards|warm regards|warmest regards|regards|"
    r"sincerely|best wishes|all the best|best|many thanks|thanks|"
    r"thank you|cheers|yours (?:sincerely|faithfully|truly))\s*[,.!]?$",
    re.IGNORECASE,
)


def strip_trailing_signoff(text: str) -> str:
    """Remove a trailing salutation (e.g. "Best regards,") and anything after it.

    LLM-written bodies often end with their own sign-off; without stripping it,
    appending the fixed SIGNATURE_BLOCK produces a duplicated "Best regards,".
    Only triggers when a line near the end is purely a salutation, so real
    body sentences are never truncated.
    """
    if not text:
        return text
    lines = text.rstrip().split("\n")
    # Look at the last few non-empty lines for a salutation-only line.
    for i in range(len(lines) - 1, max(-1, len(lines) - 6), -1):
        if _SIGNOFF_LINE.match(lines[i].strip()):
            return "\n".join(lines[:i]).rstrip()
    return text.rstrip()
