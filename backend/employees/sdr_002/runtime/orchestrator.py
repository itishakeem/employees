"""SDR-002 asyncio orchestrator — email-only pipeline.

Campaigns generate exactly 3 emails: a cold email plus two follow-ups that are
sent only if the prospect does not reply.

Pipeline:
  Stage 1: validate BDR
  Stage 2: extract PersonalizationContext
  Stage 3: pre-generation gate
  Stage 4: generate cold email
  Stage 6: generate 2-email follow-up sequence
  Stage 8: generate CRM activity record (internal tracking)
  Stage 9: compute confidence score → campaign → pending_approval

LinkedIn (stage 5) and call notes (stage 7) are intentionally not generated —
SDR-002 is an email-only outreach employee.
"""
from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from src.config import load_config
from src.memory.db import get_connection
from src.utils.logging import get_logger

from employees.sdr_002.stages.stage_01_validate import validate_bdr, BDRValidationError
from employees.sdr_002.stages.stage_02_extract import extract_context
from employees.sdr_002.stages.stage_03_gate import evaluate_gate, EscalationRequired
from employees.sdr_002.stages.stage_04_email import generate_cold_email
from employees.sdr_002.stages.stage_06_sequence import generate_sequence
from employees.sdr_002.stages.stage_08_crm import generate_crm_record
from employees.sdr_002.stages.stage_09_score import score_and_finalise

log = get_logger(__name__)

# ---------------------------------------------------------------------------
# Running-campaign guard
# ---------------------------------------------------------------------------

_running_campaigns: set[str] = set()
_campaign_buses: dict[str, asyncio.Queue] = {}


def _mark_running(campaign_id: str) -> bool:
    if campaign_id in _running_campaigns:
        return False
    _running_campaigns.add(campaign_id)
    return True


def _mark_done(campaign_id: str) -> None:
    _running_campaigns.discard(campaign_id)


def get_campaign_bus(campaign_id: str) -> asyncio.Queue:
    if campaign_id not in _campaign_buses:
        _campaign_buses[campaign_id] = asyncio.Queue()
    return _campaign_buses[campaign_id]


# ---------------------------------------------------------------------------
# Progress event
# ---------------------------------------------------------------------------

@dataclass
class CampaignProgressEvent:
    campaign_id: str
    stage_name: str
    status: str               # running | complete | failed | escalated
    escalation_reason: Optional[str] = None
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict:
        return {
            "campaign_id": self.campaign_id,
            "stage_name": self.stage_name,
            "status": self.status,
            "escalation_reason": self.escalation_reason,
            "timestamp": self.timestamp,
        }


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

def _set_campaign_status(campaign_id: str, status: str, escalation_reason: str | None = None) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            if escalation_reason:
                cur.execute(
                    """UPDATE outreach_campaigns
                       SET status = %s, escalation_reason = %s, updated_at = now()
                       WHERE id = %s::uuid""",
                    (status, escalation_reason, campaign_id),
                )
            else:
                cur.execute(
                    """UPDATE outreach_campaigns
                       SET status = %s, updated_at = now()
                       WHERE id = %s::uuid""",
                    (status, campaign_id),
                )


def _fetch_campaign(campaign_id: str) -> dict | None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM outreach_campaigns WHERE id = %s::uuid;",
                (campaign_id,),
            )
            row = cur.fetchone()
            if row is None:
                return None
            cols = [d[0] for d in cur.description]
            return dict(zip(cols, row))


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

async def run_outreach(
    campaign_id: str,
    bdr_report_id: uuid.UUID,
    campaign_settings: dict,
    event_bus: asyncio.Queue,
) -> None:
    """Execute the SDR-002 US1 pipeline for a single campaign."""
    config = load_config()
    current_stage = "validate"

    async def _emit(stage: str, status: str, escalation_reason: str | None = None) -> None:
        await event_bus.put(CampaignProgressEvent(
            campaign_id=campaign_id,
            stage_name=stage,
            status=status,
            escalation_reason=escalation_reason,
        ))

    try:
        # Stage 1 — Validate BDR
        await _emit("validate", "running")
        await asyncio.to_thread(_set_campaign_status, campaign_id, "generating")
        bdr_data = await asyncio.to_thread(validate_bdr, bdr_report_id, config)
        await _emit("validate", "complete")
        current_stage = "extract"

        # Stage 2 — Extract PersonalizationContext
        await _emit("extract", "running")
        ctx = await asyncio.to_thread(extract_context, bdr_data, campaign_settings, config)
        await _emit("extract", "complete")
        current_stage = "gate"

        # Stage 3 — Pre-generation gate
        await _emit("gate", "running")
        await asyncio.to_thread(evaluate_gate, ctx, config)
        await _emit("gate", "complete")
        current_stage = "email"

        # Stage 4 — Cold email
        await _emit("email", "running")
        cold_email_msg = await asyncio.to_thread(generate_cold_email, uuid.UUID(campaign_id), ctx, config)
        await _emit("email", "complete")
        current_stage = "linkedin"

        # Stage 6 — Follow-up sequence (2 emails, sent only if no reply)
        await _emit("sequence", "running")
        await asyncio.to_thread(generate_sequence, uuid.UUID(campaign_id), ctx, config)
        await _emit("sequence", "complete")
        current_stage = "crm"

        # Stage 8 — CRM activity record
        await _emit("crm", "running")
        await asyncio.to_thread(generate_crm_record, uuid.UUID(campaign_id), ctx, config)
        await _emit("crm", "complete")
        current_stage = "score"

        # Stage 9 — Confidence score + finalize
        await _emit("score", "running")
        await asyncio.to_thread(score_and_finalise, uuid.UUID(campaign_id), ctx, config)
        await _emit("score", "complete")

        # Signal pipeline complete
        await _emit("complete", "complete")
        log.info("SDR orchestrator: pipeline complete", extra={"campaign_id": campaign_id})

    except EscalationRequired as exc:
        log.warning(
            "SDR orchestrator: escalating",
            extra={"campaign_id": campaign_id, "stage": current_stage, "reason": exc.reason},
        )
        await asyncio.to_thread(
            _set_campaign_status, campaign_id, "escalated", exc.reason
        )
        await _emit(current_stage, "escalated", escalation_reason=exc.reason)

    except BDRValidationError as exc:
        log.error(
            "SDR orchestrator: BDR validation error",
            extra={"campaign_id": campaign_id, "error": str(exc)},
        )
        await asyncio.to_thread(
            _set_campaign_status, campaign_id, "escalated", f"BDR validation failed: {exc}"
        )
        await _emit(current_stage, "escalated", escalation_reason=str(exc))

    except Exception as exc:
        log.error(
            "SDR orchestrator: unhandled error",
            extra={"campaign_id": campaign_id, "stage": current_stage, "error": str(exc)},
        )
        await asyncio.to_thread(_set_campaign_status, campaign_id, "escalated", str(exc))
        await _emit(current_stage, "failed")

    finally:
        _mark_done(campaign_id)
