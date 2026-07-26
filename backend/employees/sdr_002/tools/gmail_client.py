"""Gmail API client — sends emails and reads inbox via OAuth2 refresh token."""
from __future__ import annotations

import base64
import email as _email
import email.mime.text

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from src.config import Config
from src.utils.logging import get_logger

log = get_logger(__name__)

# Send-only scope (used for outbound emails)
_SCOPES_SEND = ["https://www.googleapis.com/auth/gmail.send"]

# Full modify scope (needed to read inbox + send replies)
# NOTE: The refresh token must be re-generated with this scope for inbox reading to work.
# If the existing token only has gmail.send, inbox polling will fail with a 403 and log a warning.
_SCOPES_MODIFY = ["https://www.googleapis.com/auth/gmail.modify"]


def _build_service(config: Config, scopes: list[str]):
    creds = Credentials(
        token=None,
        refresh_token=config.gmail_refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=config.gmail_client_id,
        client_secret=config.gmail_client_secret,
        scopes=scopes,
    )
    creds.refresh(Request())
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def send_email(
    config: Config,
    to_address: str,
    subject: str,
    body: str,
) -> tuple[str, str]:
    """Send a plain-text email via Gmail API.

    Returns (gmail_message_id, gmail_thread_id).
    """
    if not config.gmail_enabled:
        raise RuntimeError("Gmail credentials not configured in environment.")

    sender_label = config.gmail_sender_name or config.gmail_sender_email
    from_header = f"{sender_label} <{config.gmail_sender_email}>"

    msg = email.mime.text.MIMEText(body, "plain")
    msg["From"] = from_header
    msg["To"] = to_address
    msg["Subject"] = subject

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    service = _build_service(config, _SCOPES_SEND)
    result = (
        service.users()
        .messages()
        .send(userId="me", body={"raw": raw})
        .execute()
    )

    message_id = result.get("id", "")
    thread_id = result.get("threadId", "")
    log.info(
        "Gmail send OK",
        extra={"to": to_address, "subject": subject, "gmail_id": message_id, "thread_id": thread_id},
    )
    return message_id, thread_id


def send_reply(
    config: Config,
    to_address: str,
    subject: str,
    body: str,
    thread_id: str,
) -> tuple[str, str]:
    """Send a reply in an existing Gmail thread.

    Returns (gmail_message_id, gmail_thread_id).
    """
    if not config.gmail_enabled:
        raise RuntimeError("Gmail credentials not configured in environment.")

    sender_label = config.gmail_sender_name or config.gmail_sender_email
    from_header = f"{sender_label} <{config.gmail_sender_email}>"

    msg = email.mime.text.MIMEText(body, "plain")
    msg["From"] = from_header
    msg["To"] = to_address
    msg["Subject"] = subject if subject.startswith("Re:") else f"Re: {subject}"

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    service = _build_service(config, _SCOPES_SEND)
    result = (
        service.users()
        .messages()
        .send(userId="me", body={"raw": raw, "threadId": thread_id})
        .execute()
    )

    message_id = result.get("id", "")
    returned_thread_id = result.get("threadId", thread_id)
    log.info(
        "Gmail reply sent",
        extra={"to": to_address, "thread_id": thread_id, "gmail_id": message_id},
    )
    return message_id, returned_thread_id


def fetch_thread_reply(
    config: Config,
    thread_id: str,
    sender_email: str,
) -> dict | None:
    """Check if a Gmail thread has a reply from someone other than sender_email.

    Returns a dict with keys: gmail_message_id, from_email, received_at, body_text.
    Returns None if no prospect reply found, or on permission errors (logs warning).
    """
    if not config.gmail_enabled:
        return None

    try:
        service = _build_service(config, _SCOPES_MODIFY)
        thread = (
            service.users()
            .threads()
            .get(userId="me", id=thread_id, format="full")
            .execute()
        )
    except Exception as exc:
        err_str = str(exc)
        if "insufficientPermissions" in err_str or "403" in err_str:
            log.warning(
                "Gmail inbox read failed — refresh token needs gmail.modify scope. "
                "Re-generate GMAIL_REFRESH_TOKEN with gmail.modify scope to enable inbox polling.",
                extra={"thread_id": thread_id},
            )
        else:
            log.error("Gmail thread fetch failed", extra={"thread_id": thread_id, "error": err_str})
        return None

    messages = thread.get("messages", [])
    if len(messages) <= 1:
        return None  # Only the original sent message, no reply yet

    # Find the first message NOT from our sender
    for msg in messages[1:]:  # skip the first (our outbound message)
        headers = {h["name"].lower(): h["value"] for h in msg.get("payload", {}).get("headers", [])}
        from_header = headers.get("from", "")
        date_header = headers.get("date", "")

        # Skip messages from ourselves
        if sender_email.lower() in from_header.lower():
            continue

        # Extract plain text body
        body_text = _extract_body(msg.get("payload", {}))
        if not body_text:
            continue

        # Parse From: address
        prospect_email = _parse_email_address(from_header)

        log.info(
            "Prospect reply found",
            extra={"thread_id": thread_id, "from": prospect_email, "message_id": msg["id"]},
        )
        return {
            "gmail_message_id": msg["id"],
            "from_email": prospect_email,
            "received_at": date_header,
            "body_text": body_text.strip(),
        }

    return None  # All messages are from ourselves


def _extract_body(payload: dict) -> str:
    """Recursively extract plain text from a Gmail message payload."""
    mime_type = payload.get("mimeType", "")
    body = payload.get("body", {})

    if mime_type == "text/plain":
        data = body.get("data", "")
        if data:
            return base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="replace")

    parts = payload.get("parts", [])
    for part in parts:
        text = _extract_body(part)
        if text:
            return text

    return ""


def _parse_email_address(from_header: str) -> str:
    """Extract the email address from a From: header like 'Name <email@example.com>'."""
    if "<" in from_header and ">" in from_header:
        return from_header.split("<")[1].split(">")[0].strip()
    return from_header.strip()
