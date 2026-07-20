"""No-AI-opportunity scenario test for BDS-001.

Verifies that when Stage 8 finds no automatable workflows in a company,
the final report correctly sets:
  - not_applicable = True
  - not_applicable_rationale is populated
  - recommended_digital_employee.not_applicable = True

Run with:
    pytest tests/scenarios/no_ai_opportunity.py -v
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

QUALIFIED_COMPANY = {
    "id": COMPANY_ID,
    "company_name": "Boutique Artisan Ceramics Ltd",
    "company_domain": "artisanceramics.co.uk",
    "industry": "manufacturing",
}

BUSINESS_PROFILE = {
    "id": str(uuid.uuid4()),
    "company_id": COMPANY_ID,
    "products_services": ["Handmade ceramic tableware", "Custom glazing"],
    "revenue_model": "B2C direct sales",
    "customer_segments": ["Home decor consumers", "Gift buyers"],
    "company_size_estimate": "5-10 employees",
    "growth_stage": "early_growth",
    "confidence_score": 0.6,
    "sources": [
        {
            "url": "https://artisanceramics.co.uk/about",
            "title": "About Us",
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "source_type": "official_site",
            "recency_months": 2,
        }
    ],
}

WORKFLOW_ANALYSIS = {
    "workflow_summary": "Entirely manual artisan production; each item handmade by the owner.",
    "customer_journey_summary": "Customer visits website → orders online → owner makes item → ships.",
    "communication_methods": ["Email", "Instagram DM"],
    "administrative_processes": ["Manual order tracking in spreadsheet"],
    "manual_workflows": ["Handcrafting ceramics — inherently manual"],
    "repetitive_processes": ["Weekly Etsy/Shopify order review"],
    "confidence_score": 0.55,
}

NO_OPPORTUNITY_CLAUDE_RESPONSE = {
    "opportunities": [],
    "not_applicable": True,
    "not_applicable_rationale": (
        "Boutique Artisan Ceramics is a 5-person artisan workshop where all "
        "production is inherently manual and creative. No workflows identified "
        "that would benefit from Digital Employee automation at this company size."
    ),
}

BOTTLENECK_WITH_EVIDENCE = {
    "id": str(uuid.uuid4()),
    "description": "Manual order tracking in spreadsheet causes occasional fulfilment errors",
    "bottleneck_category": "data_entry_errors",
    "business_impact": "Occasional missed orders causing customer complaints",
    "evidence": [BUSINESS_PROFILE["sources"][0]],
    "severity": "low",
    "confidence_score": 0.5,
}


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestNoAIOpportunityScenario:

    @patch("src.workflows.stage_08_opportunities.LongTermMemory")
    @patch("src.workflows.stage_08_opportunities.OpportunityRepository")
    @patch("src.workflows.stage_08_opportunities.ClaudeClient")
    def test_not_applicable_true_when_no_automatable_workflows(
        self, mock_claude_cls, mock_opp_cls, mock_ltm_cls
    ):
        """Stage 8 returns not_applicable=True when Claude finds no suitable workflows."""
        from src.workflows.stage_08_opportunities import analyse_opportunities
        from src.config import Config

        mock_claude = MagicMock()
        mock_claude.complete.return_value = json.dumps(NO_OPPORTUNITY_CLAUDE_RESPONSE)
        mock_claude_cls.return_value = mock_claude

        mock_ltm = MagicMock()
        mock_ltm.get_digital_employee_by_capability.return_value = []
        mock_ltm_cls.return_value = mock_ltm

        mock_opp_repo = MagicMock()
        mock_opp_cls.return_value = mock_opp_repo

        config = MagicMock(spec=Config)
        result = analyse_opportunities(
            assignment_id=ASSIGNMENT_ID,
            qualified_company=QUALIFIED_COMPANY,
            bottlenecks=[BOTTLENECK_WITH_EVIDENCE],
            config=config,
            working_memory=WorkingMemory(),
            opportunity_repo=mock_opp_repo,
            longterm=mock_ltm,
            claude=mock_claude,
        )

        assert result["not_applicable"] is True
        assert result["opportunity_count"] == 0
        assert result["not_applicable_rationale"], "not_applicable_rationale must be populated"
        # No opportunities should be persisted
        mock_opp_repo.create.assert_not_called()

    @patch("src.workflows.stage_08_opportunities.LongTermMemory")
    @patch("src.workflows.stage_08_opportunities.OpportunityRepository")
    @patch("src.workflows.stage_08_opportunities.ClaudeClient")
    def test_not_applicable_rationale_stored_in_working_memory(
        self, mock_claude_cls, mock_opp_cls, mock_ltm_cls
    ):
        """not_applicable_rationale is written to working memory for Stage 10."""
        from src.workflows.stage_08_opportunities import analyse_opportunities
        from src.config import Config

        mock_claude = MagicMock()
        mock_claude.complete.return_value = json.dumps(NO_OPPORTUNITY_CLAUDE_RESPONSE)
        mock_claude_cls.return_value = mock_claude

        mock_ltm = MagicMock()
        mock_ltm.get_digital_employee_by_capability.return_value = []
        mock_ltm_cls.return_value = mock_ltm

        mock_opp_repo = MagicMock()
        mock_opp_cls.return_value = mock_opp_repo

        wm = WorkingMemory()
        config = MagicMock(spec=Config)
        analyse_opportunities(
            assignment_id=ASSIGNMENT_ID,
            qualified_company=QUALIFIED_COMPANY,
            bottlenecks=[BOTTLENECK_WITH_EVIDENCE],
            config=config,
            working_memory=wm,
            opportunity_repo=mock_opp_repo,
            longterm=mock_ltm,
            claude=mock_claude,
        )

        assert wm.read("not_applicable") is True
        rationale = wm.read("not_applicable_rationale")
        assert rationale, "not_applicable_rationale must be persisted to working memory"

    def test_report_recommended_de_not_applicable_when_no_opportunities(self):
        """report_builder produces not_applicable=True in recommended_digital_employee
        when opportunity_ids is empty."""
        from src.reports.report_builder import build_report
        from unittest.mock import patch as _patch

        with _patch("src.reports.report_builder._fetch_many", return_value=[]), \
             _patch("src.reports.report_builder.get_connection"):

            report = build_report(
                report_id=str(uuid.uuid4()),
                assignment_id=ASSIGNMENT_ID,
                qualified_company={
                    "company_name": "Boutique Artisan Ceramics Ltd",
                    "company_domain": "artisanceramics.co.uk",
                    "industry": "manufacturing",
                },
                business_profile=BUSINESS_PROFILE,
                decision_maker_ids=[],
                bottleneck_ids=[],
                opportunity_ids=[],
                roi_estimate_ids=[],
                executive_summary="Small artisan workshop; no AI opportunity at this time.",
                personalized_outreach_insights="Not recommended for outreach at this stage.",
                workflow_analysis=WORKFLOW_ANALYSIS,
                no_opportunity_rationale=NO_OPPORTUNITY_CLAUDE_RESPONSE["not_applicable_rationale"],
            )

        rde = report.get("recommended_digital_employee", {})
        assert rde.get("not_applicable") is True, "recommended_digital_employee.not_applicable must be True"
        assert rde.get("not_applicable_rationale"), "not_applicable_rationale must be populated in report"
