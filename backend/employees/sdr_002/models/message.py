"""OutreachMessage, MessageType, ApprovalStatus, and ApprovalDecision models."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class MessageType(StrEnum):
    COLD_EMAIL = "cold_email"
    LINKEDIN_CONNECTION = "linkedin_connection"
    LINKEDIN_FOLLOWUP = "linkedin_followup"
    EMAIL_FOLLOWUP_1 = "email_followup_1"
    EMAIL_FOLLOWUP_2 = "email_followup_2"
    EMAIL_BREAKUP = "email_breakup"
    CALL_NOTES = "call_notes"


class MessageChannel(StrEnum):
    EMAIL = "email"
    LINKEDIN = "linkedin"
    CONTACT_FORM = "contact_form"


class ApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    EDITED = "edited"
    REJECTED = "rejected"


class ApprovalDecisionType(StrEnum):
    APPROVED = "approved"
    EDITED = "edited"
    REJECTED = "rejected"
    REGENERATED = "regenerated"


@dataclass
class OutreachMessage:
    id: uuid.UUID
    campaign_id: uuid.UUID
    message_type: MessageType
    channel: MessageChannel
    content: dict[str, Any]
    rendered_body: str
    sequence_position: int | None = None
    approval_status: ApprovalStatus = ApprovalStatus.PENDING
    outreach_confidence_score: int | None = None
    generation_attempts: int = 1
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    def is_decided(self) -> bool:
        return self.approval_status != ApprovalStatus.PENDING

    def is_sendable(self) -> bool:
        return self.approval_status in (ApprovalStatus.APPROVED, ApprovalStatus.EDITED)


@dataclass
class ApprovalDecision:
    id: uuid.UUID
    message_id: uuid.UUID
    decision: ApprovalDecisionType
    decided_by: uuid.UUID
    edited_content: dict[str, Any] | None = None
    notes: str | None = None
    decided_at: datetime = field(default_factory=datetime.utcnow)
