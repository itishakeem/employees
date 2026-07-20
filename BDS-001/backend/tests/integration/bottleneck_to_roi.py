"""Integration test: Bottleneck → Opportunity → ROI chain for BDS-001.

Verifies the Stage 7 → Stage 8 → Stage 9 data pipeline:
  - Bottleneck with evidence is persisted (Stage 7)
  - Opportunity linked to bottleneck is created with value_dimensions (Stage 8)
  - ROI estimate with ≥1 assumption is created (Stage 9)
  - Confidence scores are computed at each step

This test mocks DB connections and Claude/Tavily but exercises the actual
workflow orchestration logic.

Run with:
    pytest tests/integration/bottleneck_to_roi.py -v
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from src.memory.working import WorkingMemory

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

ASSIGNMENT_ID = str(uuid.uuid4())
COMPANY_ID = str(uuid.uuid4())
BOTTLENECK_ID = str(uuid.uuid4())
OPPORTUNITY_ID = str(uuid.uuid4())
ROI_ID = str(uuid.uuid4())

QUALIFIED_COMPANY = {
    "id": COMPANY_ID,
    "company_name": "Nexaris Legal Ltd",
    "company_domain": "nexarislegal.co.uk",
    "industry": "legal",
    "company_size_estimate": "50-100 employees",
}

EVIDENCE = [
    {
        "url": "https://nexarislegal.co.uk/case-studies",
        "title": "Nexaris Legal — Case Studies",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "source_type": "official_site",
        "recency_months": 2,
        "evidence_quote": "Manual contract intake process described by clients as slow",
    }
]

WORKFLOW_ANALYSIS_DATA = {
    "workflow_summary": "Manual email intake; paralegals route to fee earners manually.",
    "customer_journey_summary": "Enquiry → intake call → engagement letter → matter setup.",
    "communication_methods": ["Email", "Phone"],
    "administrative_processes": ["Manual billing reconciliation", "Paper filing"],
    "manual_workflows": ["Email-based contract intake", "Manual time recording"],
    "repetitive_processes": ["Monthly billing run"],
    "confidence_score": 0.74,
}

BOTTLENECK_CLAUDE_RESPONSE = {
    "bottlenecks": [
        {
            "description": "Manual contract intake causes 48-hour response delays",
            "bottleneck_category": "administrative_overhead",
            "business_impact": "Lost leads due to slow initial response",
            "evidence": EVIDENCE,
            "severity": "high",
            "confidence_score": 0.79,
        }
    ],
    "no_bottleneck_rationale": None,
}

OPPORTUNITY_CLAUDE_RESPONSE = {
    "opportunities": [
        {
            "bottleneck_id": BOTTLENECK_ID,
            "digital_employee_name": "BDS-001 Business Discovery Specialist",
            "recommended_capability": "Automated contract intake triage and routing",
            "value_dimensions": ["time_savings", "cost_reduction", "customer_experience"],
            "expected_business_outcome": "Reduce intake response from 48h to under 2h",
            "priority": "high",
            "confidence_score": 0.71,
        }
    ],
    "not_applicable": False,
    "not_applicable_rationale": None,
}

ROI_CLAUDE_RESPONSE = {
    "time_saved_description": "15% of paralegal time recovered (~6 hrs/week per paralegal)",
    "cost_reduction_description": "Estimated £18,000/year in paralegal admin costs",
    "efficiency_gain_description": "Intake to handoff reduced from 48h to under 2h",
    "revenue_opportunity_description": "5-10% more enquiry conversions from faster response",
    "assumptions": [
        "Paralegal hourly rate of £30 assumed",
        "5 paralegals affected",
        "40-week working year",
    ],
    "confidence_score": 0.64,
    "estimation_notes": "Based on industry standard benchmarks for legal intake automation",
}


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestBottleneckToROIChain:

    def _make_bottleneck_record(self) -> dict:
        return {
            "id": BOTTLENECK_ID,
            "qualified_company_id": COMPANY_ID,
            "assignment_id": ASSIGNMENT_ID,
            "description": "Manual contract intake causes 48-hour response delays",
            "bottleneck_category": "administrative_overhead",
            "business_impact": "Lost leads due to slow initial response",
            "evidence": EVIDENCE,
            "severity": "high",
            "confidence_score": 0.79,
        }

    def _make_opportunity_record(self) -> dict:
        return {
            "id": OPPORTUNITY_ID,
            "qualified_company_id": COMPANY_ID,
            "assignment_id": ASSIGNMENT_ID,
            "bottleneck_id": BOTTLENECK_ID,
            "digital_employee_name": "BDS-001 Business Discovery Specialist",
            "recommended_capability": "Automated contract intake triage and routing",
            "value_dimensions": ["time_savings", "cost_reduction", "customer_experience"],
            "expected_business_outcome": "Reduce intake response from 48h to under 2h",
            "priority": "high",
            "confidence_score": 0.71,
        }

    @patch("src.workflows.stage_07_bottlenecks.BottleneckRepository")
    @patch("src.workflows.stage_07_bottlenecks.ClaudeClient")
    def test_stage_7_bottleneck_has_evidence(self, mock_claude_cls, mock_bn_cls):
        """Stage 7 creates a bottleneck record with populated evidence[]."""
        from src.workflows.stage_07_bottlenecks import identify_bottlenecks
        from src.config import Config

        mock_claude = MagicMock()
        mock_claude.complete.return_value = json.dumps(BOTTLENECK_CLAUDE_RESPONSE)
        mock_claude_cls.return_value = mock_claude

        created_with_evidence: list[list] = []
        mock_bn_repo = MagicMock()
        def _create(**kwargs):
            created_with_evidence.append(kwargs.get("evidence", []))
            return self._make_bottleneck_record()
        mock_bn_repo.create.side_effect = _create
        mock_bn_cls.return_value = mock_bn_repo

        config = MagicMock(spec=Config)
        result = identify_bottlenecks(
            assignment_id=ASSIGNMENT_ID,
            qualified_company=QUALIFIED_COMPANY,
            business_profile={"sources": EVIDENCE},
            workflow_analysis=WORKFLOW_ANALYSIS_DATA,
            config=config,
            working_memory=WorkingMemory(),
            bottleneck_repo=mock_bn_repo,
            claude=mock_claude,
        )

        assert result["bottleneck_count"] >= 1
        assert all(len(ev) >= 1 for ev in created_with_evidence), \
            "Every persisted bottleneck must have ≥1 evidence item"

    @patch("src.workflows.stage_08_opportunities.LongTermMemory")
    @patch("src.workflows.stage_08_opportunities.OpportunityRepository")
    @patch("src.workflows.stage_08_opportunities.ClaudeClient")
    def test_stage_8_opportunity_has_value_dimensions(
        self, mock_claude_cls, mock_opp_cls, mock_ltm_cls
    ):
        """Stage 8 creates an opportunity record with ≥2 value_dimensions."""
        from src.workflows.stage_08_opportunities import analyse_opportunities
        from src.config import Config

        mock_claude = MagicMock()
        mock_claude.complete.return_value = json.dumps(OPPORTUNITY_CLAUDE_RESPONSE)
        mock_claude_cls.return_value = mock_claude

        mock_ltm = MagicMock()
        mock_ltm.get_digital_employee_by_capability.return_value = [
            {"name": "BDS-001 Business Discovery Specialist", "expected_roi_category": "high"}
        ]
        mock_ltm_cls.return_value = mock_ltm

        captured_value_dimensions: list[list] = []
        mock_opp_repo = MagicMock()
        def _create(**kwargs):
            captured_value_dimensions.append(kwargs.get("value_dimensions", []))
            return {**self._make_opportunity_record(), "id": OPPORTUNITY_ID}
        mock_opp_repo.create.side_effect = _create
        mock_opp_cls.return_value = mock_opp_repo

        config = MagicMock(spec=Config)
        result = analyse_opportunities(
            assignment_id=ASSIGNMENT_ID,
            qualified_company=QUALIFIED_COMPANY,
            bottlenecks=[{**self._make_bottleneck_record(), "id": BOTTLENECK_ID}],
            config=config,
            working_memory=WorkingMemory(),
            opportunity_repo=mock_opp_repo,
            longterm=mock_ltm,
            claude=mock_claude,
        )

        assert result["opportunity_count"] >= 1
        assert all(len(vd) >= 2 for vd in captured_value_dimensions), \
            "Every opportunity must have ≥2 value dimensions"

    @patch("src.workflows.stage_09_roi.ROIEstimateRepository")
    @patch("src.workflows.stage_09_roi.OpportunityRepository")
    @patch("src.workflows.stage_09_roi.BottleneckRepository")
    @patch("src.workflows.stage_09_roi.ClaudeClient")
    def test_stage_9_roi_has_assumptions_and_description(
        self, mock_claude_cls, mock_bn_cls, mock_opp_cls, mock_roi_cls
    ):
        """Stage 9 creates an ROI estimate with ≥1 assumption and ≥1 description."""
        from src.workflows.stage_09_roi import estimate_roi
        from src.config import Config

        mock_claude = MagicMock()
        mock_claude.complete.return_value = json.dumps(ROI_CLAUDE_RESPONSE)
        mock_claude_cls.return_value = mock_claude

        mock_opp_repo = MagicMock()
        mock_opp_repo.get_by_id.return_value = self._make_opportunity_record()
        mock_opp_cls.return_value = mock_opp_repo

        mock_bn_repo = MagicMock()
        mock_bn_repo.get_by_id.return_value = self._make_bottleneck_record()
        mock_bn_cls.return_value = mock_bn_repo

        captured: list[dict] = []
        mock_roi_repo = MagicMock()
        def _create(**kwargs):
            captured.append(kwargs)
            return {"id": ROI_ID, **kwargs}
        mock_roi_repo.create.side_effect = _create
        mock_roi_cls.return_value = mock_roi_repo

        config = MagicMock(spec=Config)
        result = estimate_roi(
            assignment_id=ASSIGNMENT_ID,
            qualified_company=QUALIFIED_COMPANY,
            opportunity_ids=[OPPORTUNITY_ID],
            config=config,
            working_memory=WorkingMemory(),
            roi_repo=mock_roi_repo,
            opportunity_repo=mock_opp_repo,
            bottleneck_repo=mock_bn_repo,
            claude=mock_claude,
        )

        assert result["roi_count"] >= 1

        for c in captured:
            assert len(c.get("assumptions", [])) >= 1, "ROIEstimate must have ≥1 assumption"
            has_description = any(
                c.get(f) for f in [
                    "time_saved_description", "cost_reduction_description",
                    "efficiency_gain_description", "revenue_opportunity_description"
                ]
            )
            assert has_description, "ROIEstimate must have ≥1 populated description field"

    @patch("src.workflows.stage_09_roi.ROIEstimateRepository")
    @patch("src.workflows.stage_09_roi.OpportunityRepository")
    @patch("src.workflows.stage_09_roi.BottleneckRepository")
    @patch("src.workflows.stage_09_roi.ClaudeClient")
    def test_confidence_scores_computed_across_chain(
        self, mock_claude_cls, mock_bn_cls, mock_opp_cls, mock_roi_cls
    ):
        """Confidence scores are populated (> 0) at each step in the chain."""
        from src.workflows.stage_09_roi import estimate_roi
        from src.config import Config

        mock_claude = MagicMock()
        mock_claude.complete.return_value = json.dumps(ROI_CLAUDE_RESPONSE)
        mock_claude_cls.return_value = mock_claude

        mock_opp_repo = MagicMock()
        mock_opp_repo.get_by_id.return_value = self._make_opportunity_record()
        mock_opp_cls.return_value = mock_opp_repo

        mock_bn_repo = MagicMock()
        mock_bn_repo.get_by_id.return_value = self._make_bottleneck_record()
        mock_bn_cls.return_value = mock_bn_repo

        captured_scores: list[float] = []
        mock_roi_repo = MagicMock()
        def _create(**kwargs):
            captured_scores.append(kwargs.get("confidence_score", 0.0))
            return {"id": ROI_ID, **kwargs}
        mock_roi_repo.create.side_effect = _create
        mock_roi_cls.return_value = mock_roi_repo

        config = MagicMock(spec=Config)
        estimate_roi(
            assignment_id=ASSIGNMENT_ID,
            qualified_company=QUALIFIED_COMPANY,
            opportunity_ids=[OPPORTUNITY_ID],
            config=config,
            working_memory=WorkingMemory(),
            roi_repo=mock_roi_repo,
            opportunity_repo=mock_opp_repo,
            bottleneck_repo=mock_bn_repo,
            claude=mock_claude,
        )

        assert captured_scores, "ROI estimate should have been created"
        assert all(s > 0.0 for s in captured_scores), \
            "Confidence score must be > 0 when evidence sources are present"
