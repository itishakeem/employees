"""Stage 3 — Pre-Generation Decision Gate.

Evaluates all 5 gateway conditions (FR-005) and 6 escalation triggers (FR-006).
Any failure raises EscalationRequired — never silently continues.
"""
from __future__ import annotations

from src.config import Config
from src.utils.logging import get_logger
from employees.sdr_002.models.personalization import PersonalizationContext

log = get_logger(__name__)


class EscalationRequired(Exception):
    """Raised when the gate fails; carries the escalation reason."""

    def __init__(self, reason: str, trigger: str) -> None:
        super().__init__(reason)
        self.reason = reason
        self.trigger = trigger  # which FR-006 trigger fired


def evaluate_gate(ctx: PersonalizationContext, config: Config) -> None:
    """Check all gate conditions.

    Raises EscalationRequired if any condition fails (FR-005 / FR-006).
    Returns None on pass.
    """
    threshold = config.sdr_confidence_threshold

    # FR-006 trigger 1: confidence below threshold
    confidence_pct = int(ctx.bdr_confidence_score * 100)
    if confidence_pct < threshold:
        _escalate(
            f"BDR confidence score {confidence_pct} is below the required threshold of {threshold}.",
            "confidence_below_threshold",
        )

    # FR-005 condition 1: business context understood
    if not ctx.company_name or not ctx.industry:
        _escalate(
            "Business context is incomplete: company_name or industry is missing from the BDR.",
            "business_context_missing",
        )

    # FR-005 condition 2 / FR-006 trigger 6: workflow understood
    if not ctx.workflow_summary or len(ctx.workflow_summary.strip()) < 20:
        _escalate(
            "Operational workflow is absent or too thin to personalize outreach.",
            "workflow_missing",
        )

    # FR-005 condition 3: at least one clear bottleneck
    if not ctx.primary_bottleneck:
        _escalate(
            "No business bottleneck identified in the BDR. Cannot generate evidence-based outreach.",
            "bottleneck_missing",
        )

    # FR-005 condition 4 / FR-006 trigger 3: measurable value opportunity
    if not ctx.primary_ai_opportunity:
        _escalate(
            "No AI opportunity identified in the BDR. Outreach would lack a specific solution.",
            "ai_opportunity_unclear",
        )

    # FR-006 trigger 4: offer mismatch (no matched TechNova offer)
    if not ctx.matched_technova_offer:
        _escalate(
            "No matching TechNova offer found for the identified opportunity. "
            "Update the Offer Library or select a campaign manually.",
            "offer_mismatch",
        )

    # FR-006 trigger 2: decision maker missing
    if not ctx.decision_maker_name and not ctx.decision_maker_role:
        _escalate(
            "Decision maker information is absent from the BDR. "
            "Outreach requires a named or role-identified contact.",
            "decision_maker_missing",
        )

    # FR-005 condition 5: confidence meets threshold (already checked above)
    # All conditions passed
    log.info(
        "Stage 3: Gate PASSED",
        extra={
            "company": ctx.company_name,
            "confidence_pct": confidence_pct,
            "threshold": threshold,
        },
    )


def _escalate(reason: str, trigger: str) -> None:
    log.warning("Stage 3: Gate FAILED — escalating", extra={"reason": reason, "trigger": trigger})
    raise EscalationRequired(reason=reason, trigger=trigger)
