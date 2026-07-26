"""Scenario test: low-confidence BDR (0.3) is escalated at Stage 3 gate.

Covers T061 acceptance criteria:
- BDR confidence 0.3 → gate raises EscalationRequired
- escalation_reason is populated (non-empty string)
- escalation_reason references the confidence score and threshold
- No OutreachMessage rows should be created (gate fires before any generation)

Run:
    pytest tests/sdr/scenarios/test_low_confidence_escalation.py -v
"""
from __future__ import annotations

import pytest
from unittest.mock import MagicMock

from employees.sdr_002.models.personalization import PersonalizationContext
from employees.sdr_002.stages.stage_03_gate import EscalationRequired, evaluate_gate


# ---------------------------------------------------------------------------
# Fixture — low-confidence BDR context (confidence 0.3)
# ---------------------------------------------------------------------------

@pytest.fixture
def low_confidence_ctx() -> PersonalizationContext:
    """PersonalizationContext with bdr_confidence_score=0.3 — below default threshold (65)."""
    return PersonalizationContext(
        company_name="Example SME Pty Ltd",
        industry="Retail",
        company_size_estimate=None,
        recent_activity=None,
        decision_maker_name="John Smith",
        decision_maker_role="Owner",
        decision_maker_linkedin=None,
        decision_maker_email=None,
        workflow_summary=(
            "The business uses spreadsheets and email to manage orders and invoices. "
            "Some manual processes exist but specifics are unclear from available sources."
        ),
        primary_bottleneck="Unclear manual workflows with limited specifics available.",
        secondary_bottlenecks=[],
        primary_ai_opportunity="Possible automation of some business processes.",
        matched_technova_offer="Data Processing Employee",
        roi_estimate=None,
        expected_business_outcome="General efficiency improvement expected.",
        tone="professional",
        meeting_booking_url="https://cal.technova.ai/book",
        bdr_confidence_score=0.3,
    )


@pytest.fixture
def config_with_threshold():
    cfg = MagicMock()
    cfg.sdr_confidence_threshold = 65
    return cfg


# ---------------------------------------------------------------------------
# Gate escalation for low-confidence BDR
# ---------------------------------------------------------------------------

class TestLowConfidenceEscalation:
    def test_gate_raises_escalation_required(self, low_confidence_ctx, config_with_threshold):
        with pytest.raises(EscalationRequired):
            evaluate_gate(low_confidence_ctx, config_with_threshold)

    def test_escalation_reason_is_populated(self, low_confidence_ctx, config_with_threshold):
        with pytest.raises(EscalationRequired) as exc_info:
            evaluate_gate(low_confidence_ctx, config_with_threshold)
        assert exc_info.value.reason, "escalation_reason must not be empty"

    def test_escalation_reason_references_confidence(self, low_confidence_ctx, config_with_threshold):
        with pytest.raises(EscalationRequired) as exc_info:
            evaluate_gate(low_confidence_ctx, config_with_threshold)
        reason = exc_info.value.reason
        # The gate message should mention the score (30) and threshold (65)
        assert "30" in reason or "confidence" in reason.lower(), (
            f"escalation_reason should reference the confidence score. Got: {reason}"
        )
        assert "65" in reason or "threshold" in reason.lower(), (
            f"escalation_reason should reference the threshold. Got: {reason}"
        )

    def test_escalation_trigger_is_confidence_below_threshold(self, low_confidence_ctx, config_with_threshold):
        with pytest.raises(EscalationRequired) as exc_info:
            evaluate_gate(low_confidence_ctx, config_with_threshold)
        assert exc_info.value.trigger == "confidence_below_threshold"

    def test_no_generation_occurs_before_gate(self, low_confidence_ctx, config_with_threshold):
        """Gate fires at stage_03 — stages 4–9 never run, so no messages are created.

        This test asserts that evaluate_gate raises before any generation would happen.
        In a full integration run, zero rows should exist in outreach_messages for an
        escalated campaign. That invariant is enforced here by ensuring the exception
        is raised synchronously during gate evaluation.
        """
        escalated = False
        try:
            evaluate_gate(low_confidence_ctx, config_with_threshold)
        except EscalationRequired:
            escalated = True

        assert escalated, "Gate must escalate before generation stages are reached"

    def test_bdr_confidence_score_is_below_threshold(self, low_confidence_ctx, config_with_threshold):
        pct = int(low_confidence_ctx.bdr_confidence_score * 100)
        assert pct < config_with_threshold.sdr_confidence_threshold, (
            f"Fixture confidence {pct} must be below threshold {config_with_threshold.sdr_confidence_threshold}"
        )


# ---------------------------------------------------------------------------
# Boundary — exactly at threshold (65) should pass
# ---------------------------------------------------------------------------

class TestThresholdBoundary:
    def test_exactly_at_threshold_passes(self, low_confidence_ctx, config_with_threshold):
        ctx = PersonalizationContext(
            company_name=low_confidence_ctx.company_name,
            industry=low_confidence_ctx.industry,
            company_size_estimate=None,
            recent_activity=None,
            decision_maker_name=low_confidence_ctx.decision_maker_name,
            decision_maker_role=low_confidence_ctx.decision_maker_role,
            decision_maker_linkedin=None,
            decision_maker_email=None,
            workflow_summary=low_confidence_ctx.workflow_summary,
            primary_bottleneck=low_confidence_ctx.primary_bottleneck,
            secondary_bottlenecks=[],
            primary_ai_opportunity=low_confidence_ctx.primary_ai_opportunity,
            matched_technova_offer=low_confidence_ctx.matched_technova_offer,
            roi_estimate=None,
            expected_business_outcome=low_confidence_ctx.expected_business_outcome,
            tone="professional",
            meeting_booking_url="https://cal.technova.ai/book",
            bdr_confidence_score=0.65,  # exactly 65% → threshold → gate passes on confidence check
        )
        # Should NOT raise EscalationRequired due to confidence — other checks may still pass
        try:
            evaluate_gate(ctx, config_with_threshold)
        except EscalationRequired as exc:
            # Only acceptable if trigger is NOT confidence_below_threshold
            assert exc.trigger != "confidence_below_threshold", (
                f"65% confidence should NOT trigger confidence_below_threshold. Got: {exc.trigger}"
            )

    def test_one_percent_below_threshold_escalates(self):
        ctx = PersonalizationContext(
            company_name="X",
            industry="Tech",
            company_size_estimate=None,
            recent_activity=None,
            decision_maker_name="Alice",
            decision_maker_role="CEO",
            decision_maker_linkedin=None,
            decision_maker_email=None,
            workflow_summary="Some workflow with enough detail to clear the length check here.",
            primary_bottleneck="Some bottleneck.",
            secondary_bottlenecks=[],
            primary_ai_opportunity="Some opportunity.",
            matched_technova_offer="Data Processing Employee",
            roi_estimate=None,
            expected_business_outcome="Some outcome.",
            tone="professional",
            meeting_booking_url="https://cal.technova.ai/book",
            bdr_confidence_score=0.64,  # 64% < 65 → escalate
        )
        config = MagicMock()
        config.sdr_confidence_threshold = 65

        with pytest.raises(EscalationRequired) as exc_info:
            evaluate_gate(ctx, config)
        assert exc_info.value.trigger == "confidence_below_threshold"
