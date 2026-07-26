"""OutreachCampaign, CampaignStatus, and OutreachSequence models."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class CampaignStatus(StrEnum):
    DRAFT = "draft"
    GENERATING = "generating"
    PENDING_APPROVAL = "pending_approval"
    READY_TO_SEND = "ready_to_send"
    ESCALATED = "escalated"
    REJECTED = "rejected"


@dataclass
class OutreachCampaign:
    id: uuid.UUID
    bdr_report_id: uuid.UUID
    company_id: uuid.UUID
    campaign_settings: dict[str, Any]
    status: CampaignStatus
    decision_maker_id: uuid.UUID | None = None
    outreach_confidence_score: int | None = None
    escalation_reason: str | None = None
    created_by: uuid.UUID | None = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    def is_terminal(self) -> bool:
        return self.status in (
            CampaignStatus.READY_TO_SEND,
            CampaignStatus.ESCALATED,
            CampaignStatus.REJECTED,
        )


@dataclass
class SequenceStep:
    step: int
    message_type: str
    recommended_send_day: int


@dataclass
class OutreachSequence:
    id: uuid.UUID
    campaign_id: uuid.UUID
    schedule: list[SequenceStep]
    current_step: int = 0
    created_at: datetime = field(default_factory=datetime.utcnow)

    @property
    def next_step(self) -> SequenceStep | None:
        if self.current_step < len(self.schedule):
            return self.schedule[self.current_step]
        return None
