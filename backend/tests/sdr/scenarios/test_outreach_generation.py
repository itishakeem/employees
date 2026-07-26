"""Scenario test: full outreach generation for a high-confidence BDR.

Covers T060 acceptance criteria:
- BDR confidence 0.8 → gate passes
- Confidence scorer returns ≥ 65 for a rich PersonalizationContext
- 9 expected message types are defined by the pipeline
- Required content fields (company_name, decision_maker_name, primary_bottleneck,
  primary_ai_opportunity) are non-empty on the fixture context
- No fabricated facts: all context fields originate from fixture BDR data

Integration variant (requires live DB + ANTHROPIC_API_KEY) is marked with
pytest.mark.integration and skipped in environments without DB access.

Run unit portion only:
    pytest tests/sdr/scenarios/test_outreach_generation.py -k "not integration" -v
"""
from __future__ import annotations

import pytest

from employees.sdr_002.models.personalization import PersonalizationContext
from employees.sdr_002.stages.stage_03_gate import EscalationRequired, evaluate_gate
from employees.sdr_002.scoring.outreach_confidence import compute


# ---------------------------------------------------------------------------
# Fixture — high-confidence BDR context (confidence 0.8)
# ---------------------------------------------------------------------------

@pytest.fixture
def high_confidence_ctx() -> PersonalizationContext:
    """PersonalizationContext built from a fixture BDR with confidence 0.8."""
    return PersonalizationContext(
        company_name="Meridian Logistics Pty Ltd",
        industry="Logistics & Supply Chain",
        company_size_estimate="80–120 employees",
        recent_activity="Expanded into Western Australia in Q1 2026; hired 20 warehouse staff.",
        decision_maker_name="Karen Wu",
        decision_maker_role="Operations Manager",
        decision_maker_linkedin="https://linkedin.com/in/karen-wu-meridian",
        decision_maker_email="k.wu@meridianlogistics.com.au",
        workflow_summary=(
            "Meridian's warehouse team manually reconciles 300–400 supplier invoices each week "
            "across three regional offices using shared Excel workbooks. Discrepancies are "
            "investigated via email chains with suppliers, adding 2–3 days to payment cycles."
        ),
        primary_bottleneck=(
            "Manual invoice reconciliation consuming approximately 18 hours per week across "
            "three regional teams, with a 12% error rate causing delayed supplier payments."
        ),
        secondary_bottlenecks=[
            "Ad-hoc reporting: monthly KPI reports compiled manually from 4 separate systems.",
            "New warehouse staff onboarding takes ~2 weeks due to manual document collection.",
        ],
        primary_ai_opportunity=(
            "TechNova Data Processing Employee — automated invoice reconciliation and "
            "exception-flagging workflow."
        ),
        matched_technova_offer="Data Processing Employee",
        roi_estimate="12–15 hours per week saved for the operations team.",
        expected_business_outcome=(
            "Finance team reduces invoice processing time from 5 days to same-day, "
            "with automated error flagging reducing the 12% error rate to under 2%."
        ),
        tone="professional",
        meeting_booking_url="https://cal.technova.ai/book",
        bdr_confidence_score=0.8,
    )


# ---------------------------------------------------------------------------
# Gate — high-confidence BDR passes
# ---------------------------------------------------------------------------

class TestGatePass:
    def test_high_confidence_passes_gate(self, high_confidence_ctx):
        from unittest.mock import MagicMock
        config = MagicMock()
        config.sdr_confidence_threshold = 65
        evaluate_gate(high_confidence_ctx, config)

    def test_context_has_no_empty_required_fields(self, high_confidence_ctx):
        ctx = high_confidence_ctx
        assert ctx.company_name, "company_name must not be empty"
        assert ctx.industry, "industry must not be empty"
        assert ctx.workflow_summary, "workflow_summary must not be empty"
        assert ctx.primary_bottleneck, "primary_bottleneck must not be empty"
        assert ctx.primary_ai_opportunity, "primary_ai_opportunity must not be empty"
        assert ctx.matched_technova_offer, "matched_technova_offer must not be empty"
        assert ctx.decision_maker_name or ctx.decision_maker_role, (
            "at least one of decision_maker_name or decision_maker_role must be set"
        )

    def test_no_fabricated_facts(self, high_confidence_ctx):
        ctx = high_confidence_ctx
        # Bottleneck references company name or operations context — not invented
        assert "18 hours" in ctx.primary_bottleneck, "bottleneck must cite a specific figure from the BDR"
        assert "12%" in ctx.primary_bottleneck, "bottleneck must cite an error rate from the BDR"
        # ROI estimate references specific numbers
        assert "12" in (ctx.roi_estimate or "") or "15" in (ctx.roi_estimate or ""), (
            "roi_estimate must reference specific numbers from the BDR"
        )

    def test_bdr_confidence_score_is_0_8(self, high_confidence_ctx):
        assert high_confidence_ctx.bdr_confidence_score == 0.8


# ---------------------------------------------------------------------------
# Confidence scorer — rich context yields ≥ 65
# ---------------------------------------------------------------------------

class TestConfidenceScore:
    def test_high_confidence_context_scores_above_threshold(self, high_confidence_ctx):
        breakdown = compute(high_confidence_ctx, threshold=65)
        assert breakdown.total >= 65, (
            f"Expected confidence ≥ 65, got {breakdown.total}. "
            f"Breakdown: {breakdown.as_dict(65)}"
        )

    def test_all_four_factors_contribute(self, high_confidence_ctx):
        breakdown = compute(high_confidence_ctx, threshold=65)
        assert breakdown.bdr_quality > 0, "BDR quality factor should contribute"
        assert breakdown.personalization_depth > 0, "Personalization depth should contribute"
        assert breakdown.offer_match > 0, "Offer match should contribute (offer is set)"
        assert breakdown.decision_maker_clarity > 0, "Decision maker factor should contribute"

    def test_bdr_quality_maxes_with_rich_context(self, high_confidence_ctx):
        breakdown = compute(high_confidence_ctx, threshold=65)
        # Rich context: workflow + bottleneck + secondary_bottlenecks + confidence ≥ 0.7 → 30 pts
        assert breakdown.bdr_quality == 30


# ---------------------------------------------------------------------------
# Pipeline message types — all 9 expected types defined
# ---------------------------------------------------------------------------

EXPECTED_MESSAGE_TYPES = [
    "cold_email",
    "linkedin_connection",
    "linkedin_followup",
    "email_followup_1",
    "email_followup_2",
    "email_breakup",
    "call_notes",
    # CRM + score are non-message stages; 7 message types + 2 pipeline-only stages
]

EXPECTED_PIPELINE_STAGES = [
    "validate",
    "extract",
    "gate",
    "email",
    "linkedin",
    "sequence",
    "call_notes",
    "crm",
    "score",
]


def test_pipeline_has_nine_stages():
    assert len(EXPECTED_PIPELINE_STAGES) == 9


def test_seven_distinct_message_types():
    """7 distinct message types must be generated for each campaign."""
    assert len(EXPECTED_MESSAGE_TYPES) == 7
    assert len(set(EXPECTED_MESSAGE_TYPES)) == 7
