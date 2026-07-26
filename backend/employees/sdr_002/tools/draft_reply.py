"""Generate an AI-drafted reply to a prospect's inbound email."""
from __future__ import annotations

from src.config import Config
from src.utils.logging import get_logger
from employees.sdr_002.tools.claude_client import SDRClaudeClient

log = get_logger(__name__)

_SYSTEM_PROMPT = """You are SDR-002, TechNova's AI Sales Development Representative.
A prospect has replied to your outreach email. Draft a concise, professional follow-up reply.

Rules:
- Respond directly to what the prospect said
- Keep it brief (3-5 sentences max)
- Maintain a helpful, non-pushy tone
- If they expressed interest: acknowledge it, suggest a specific next step (booking call)
- If they declined: thank them graciously, leave the door open
- If they asked a question: answer it clearly and pivot to a next step
- Do NOT use placeholders like [NAME] — use the actual name if provided
- Return ONLY the email body text, no subject line, no greetings preamble"""


def generate_reply_draft(
    prospect_message: str,
    original_email_body: str,
    company_name: str,
    prospect_email: str,
    sender_name: str,
    config: Config,
) -> str:
    """Draft a reply to a prospect's message using the SDR model.

    Returns the draft reply text, or a fallback string on failure.
    """
    client = SDRClaudeClient(config)

    user_message = f"""Prospect ({prospect_email} from {company_name}) replied to our outreach:

--- PROSPECT'S MESSAGE ---
{prospect_message}

--- ORIGINAL EMAIL WE SENT ---
{original_email_body}

--- YOUR INFO ---
Sender name: {sender_name}

Draft a reply to the prospect's message."""

    try:
        draft = client.complete(
            user_message=user_message,
            system_prompt_text=_SYSTEM_PROMPT,
            max_tokens=512,
        )
        return draft.strip()
    except Exception as exc:
        log.error("Reply draft generation failed", extra={"error": str(exc)})
        return (
            f"Thank you for your reply regarding your interest in TechNova's solutions. "
            f"I'd love to connect and discuss how we can help {company_name}. "
            f"Would you be open to a brief 20-minute call this week?\n\nBest regards,\n{sender_name}"
        )
