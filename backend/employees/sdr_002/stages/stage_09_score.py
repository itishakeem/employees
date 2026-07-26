"""Stage 9 — Outreach Confidence Scoring.

Computes the 4-factor confidence score, persists the result to
outreach_campaigns, sets status = pending_approval, and clears
working memory for this campaign.
"""
from __future__ import annotations

import json
import uuid

from src.config import Config
from src.memory.db import get_connection
from src.utils.logging import get_logger
from employees.sdr_002.models.personalization import PersonalizationContext
from employees.sdr_002.scoring.outreach_confidence import ConfidenceBreakdown, compute

log = get_logger(__name__)


def score_and_finalise(
    campaign_id: uuid.UUID,
    ctx: PersonalizationContext,
    config: Config,
) -> ConfidenceBreakdown:
    """Compute outreach confidence score, update campaign, clear working memory."""
    breakdown = compute(ctx, threshold=config.sdr_confidence_threshold)
    score_dict = breakdown.as_dict(threshold=config.sdr_confidence_threshold)
    campaign_id_str = str(campaign_id)

    def _update():
        with get_connection() as conn:
            with conn.cursor() as cur:
                # Update campaign: score + status → pending_approval
                # Also merge score breakdown into campaign_settings JSONB
                cur.execute(
                    """
                    UPDATE outreach_campaigns
                    SET outreach_confidence_score = %s,
                        status = 'pending_approval',
                        campaign_settings = campaign_settings || %s::jsonb,
                        updated_at = now()
                    WHERE id = %s::uuid
                    """,
                    (
                        breakdown.total,
                        json.dumps({"confidence_breakdown": score_dict}),
                        campaign_id_str,
                    ),
                )

    _update()

    # Clear per-campaign working memory (Principle IX — no context leakage)
    from employees.sdr_002.memory import working
    working.clear(campaign_id)

    log.info(
        "Stage 9: Confidence scored — campaign pending_approval",
        extra={
            "campaign_id": campaign_id_str,
            "total": breakdown.total,
            "threshold": config.sdr_confidence_threshold,
            "result": score_dict["result"],
        },
    )
    return breakdown
