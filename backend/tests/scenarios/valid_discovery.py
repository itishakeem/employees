"""Integration scenario: valid end-to-end discovery (Stage 1 + Stage 10).

Mocks stages 2-9 with fixture outputs and verifies that Stage 10
produces completion_status=complete with all 8 DoS fields populated.

Run with:
    pytest tests/scenarios/valid_discovery.py -v
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Fixtures — representative data for all 8 DoS sections
# ---------------------------------------------------------------------------

ASSIGNMENT_ID = str(uuid.uuid4())
COMPANY_ID = str(uuid.uuid4())
REPORT_ID = str(uuid.uuid4())

QUALIFIED_COMPANY = {
    "id": COMPANY_ID,
    "company_name": "Nexaris Legal Ltd",
    "company_domain": "nexarislegal.co.uk",
    "industry": "legal",
    "operational_status": "active",
}

BUSINESS_PROFILE = {
    "id": str(uuid.uuid4()),
    "company_id": COMPANY_ID,
    "products_services": ["Commercial contract review", "Dispute resolution", "IP licensing"],
    "revenue_model": "Hourly billing + retainer",
    "customer_segments": ["SME corporates", "Tech startups"],
    "company_size_estimate": "50-100 employees",
    "growth_stage": "growth",
    "confidence_score": 0.82,
    "sources": [
        {
            "url": "https://nexarislegal.co.uk/about",
            "title": "About Nexaris Legal",
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "source_type": "official_site",
            "recency_months": 1,
        }
    ],
}

WORKFLOW_ANALYSIS = {
    "workflow_summary": "Manual contract intake via email; paralegals manually route to fee earners",
    "customer_journey_summary": "Client enquiry → intake call → engagement letter → matter setup → billing",
    "communication_methods": ["Email", "Phone", "Client portal"],
    "administrative_processes": ["Manual billing reconciliation", "Paper-based file archiving"],
    "manual_workflows": ["Email-based document intake", "Manual matter status updates"],
    "repetitive_processes": ["Monthly billing run", "Time recording reconciliation"],
    "confidence_score": 0.74,
}

DECISION_MAKERS_RAW = [
    {
        "id": str(uuid.uuid4()),
        "company_id": COMPANY_ID,
        "full_name": "Sarah Okafor",
        "role": "Managing Partner",
        "role_category": "c_suite",
        "linkedin_url": "https://linkedin.com/in/sarahokafor",
        "public_contact_info": None,
        "source_url": "https://nexarislegal.co.uk/team",
        "confidence_score": 0.88,
    }
]

BOTTLENECKS_RAW = [
    {
        "id": str(uuid.uuid4()),
        "company_id": COMPANY_ID,
        "description": "Manual contract intake causes 48-hour response delays",
        "bottleneck_category": "administrative_overhead",
        "business_impact": "Lost leads due to slow response time; fee earner time wasted on intake",
        "evidence": [
            {
                "url": "https://nexarislegal.co.uk/case-studies",
                "title": "Client testimonials mentioning response time",
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "source_type": "official_site",
                "recency_months": 3,
            }
        ],
        "severity": "high",
        "confidence_score": 0.79,
    }
]

OPPORTUNITIES_RAW = [
    {
        "id": str(uuid.uuid4()),
        "company_id": COMPANY_ID,
        "bottleneck_id": BOTTLENECKS_RAW[0]["id"],
        "digital_employee_name": "BDS-001 Business Discovery Specialist",
        "recommended_capability": "Automated intake triage and routing",
        "value_dimensions": ["time_savings", "cost_reduction", "customer_experience"],
        "expected_business_outcome": "Reduce intake response time from 48h to under 2h; free 15% of paralegal capacity",
        "priority": "high",
        "confidence_score": 0.71,
    }
]

ROI_ESTIMATES_RAW = [
    {
        "id": str(uuid.uuid4()),
        "company_id": COMPANY_ID,
        "time_saved_description": "15% of paralegal time recovered (~6 hrs/week per paralegal)",
        "cost_reduction_description": "Estimated £18,000/year in paralegal admin costs",
        "efficiency_gain_description": "Intake to fee earner handoff reduced from 48h to under 2h",
        "revenue_opportunity_description": "Faster intake could capture an estimated 5–10% more enquiry conversions",
        "assumptions": [
            "Paralegal hourly rate of £30 assumed",
            "5 paralegals affected",
            "40-week working year",
        ],
        "confidence_score": 0.64,
    }
]

EXECUTIVE_SUMMARY = (
    "Nexaris Legal Ltd is a growth-stage UK law firm (50–100 employees) with a significant "
    "administrative bottleneck in manual contract intake. The manual email routing process causes "
    "48-hour response delays, impacting both lead conversion and fee earner productivity. "
    "An automated intake triage Digital Employee is strongly recommended."
)

OUTREACH_INSIGHTS = (
    "Approach Managing Partner Sarah Okafor directly via LinkedIn. Lead with the 48-hour intake "
    "delay finding — cite the case study testimonials on the website as evidence. "
    "Frame the DE recommendation as 'giving your paralegals their afternoons back' to align "
    "with the firm's known culture of work-life balance."
)


# ---------------------------------------------------------------------------
# Helper: inject fixture data bypassing DB queries
# ---------------------------------------------------------------------------

def _make_fetch_many(dm_ids, bn_ids, opp_ids, roi_ids):
    """Return a side_effect function for report_builder._fetch_many."""
    table_map = {
        "decision_maker_profiles": DECISION_MAKERS_RAW,
        "bottlenecks": BOTTLENECKS_RAW,
        "digital_employee_opportunities": OPPORTUNITIES_RAW,
        "roi_estimates": ROI_ESTIMATES_RAW,
    }
    def _fetch(table, ids):
        return table_map.get(table, [])
    return _fetch


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestValidDiscoveryScenario:
    """End-to-end scenario: stages 2-9 produce fixture outputs, Stage 10 compiles report."""

    @patch("src.workflows.stage_10_report._persist_report", return_value=REPORT_ID)
    @patch("src.reports.report_builder._fetch_many")
    def test_stage_10_produces_complete_status(self, mock_fetch_many, mock_persist):
        """Stage 10 returns completion_status=complete when all DoC criteria are met."""
        from src.workflows.stage_10_report import compile_report

        mock_fetch_many.side_effect = _make_fetch_many(
            [dm["id"] for dm in DECISION_MAKERS_RAW],
            [bn["id"] for bn in BOTTLENECKS_RAW],
            [op["id"] for op in OPPORTUNITIES_RAW],
            [roi["id"] for roi in ROI_ESTIMATES_RAW],
        )

        result = compile_report(
            assignment_id=ASSIGNMENT_ID,
            company_id=COMPANY_ID,
            qualified_company=QUALIFIED_COMPANY,
            business_profile=BUSINESS_PROFILE,
            decision_maker_ids=[dm["id"] for dm in DECISION_MAKERS_RAW],
            bottleneck_ids=[bn["id"] for bn in BOTTLENECKS_RAW],
            opportunity_ids=[op["id"] for op in OPPORTUNITIES_RAW],
            roi_estimate_ids=[roi["id"] for roi in ROI_ESTIMATES_RAW],
            executive_summary=EXECUTIVE_SUMMARY,
            personalized_outreach_insights=OUTREACH_INSIGHTS,
            workflow_analysis=WORKFLOW_ANALYSIS,
            persist=True,
        )

        assert result["completion_status"] == "complete", (
            f"Expected 'complete', got '{result['completion_status']}'. "
            f"Failed DoC: {[k for k, v in result['doc_results'].items() if not v]}"
        )
        assert result["passed_count"] == 10

    @patch("src.workflows.stage_10_report._persist_report", return_value=REPORT_ID)
    @patch("src.reports.report_builder._fetch_many")
    def test_stage_10_report_has_all_8_dos_fields(self, mock_fetch_many, _mock_persist):
        """Assembled report contains all 8 DoS question sections with content."""
        from src.workflows.stage_10_report import compile_report

        mock_fetch_many.side_effect = _make_fetch_many(
            [dm["id"] for dm in DECISION_MAKERS_RAW],
            [bn["id"] for bn in BOTTLENECKS_RAW],
            [op["id"] for op in OPPORTUNITIES_RAW],
            [roi["id"] for roi in ROI_ESTIMATES_RAW],
        )

        result = compile_report(
            assignment_id=ASSIGNMENT_ID,
            company_id=COMPANY_ID,
            qualified_company=QUALIFIED_COMPANY,
            business_profile=BUSINESS_PROFILE,
            decision_maker_ids=[dm["id"] for dm in DECISION_MAKERS_RAW],
            bottleneck_ids=[bn["id"] for bn in BOTTLENECKS_RAW],
            opportunity_ids=[op["id"] for op in OPPORTUNITIES_RAW],
            roi_estimate_ids=[roi["id"] for roi in ROI_ESTIMATES_RAW],
            executive_summary=EXECUTIVE_SUMMARY,
            personalized_outreach_insights=OUTREACH_INSIGHTS,
            workflow_analysis=WORKFLOW_ANALYSIS,
            persist=True,
        )

        report = result["report"]
        dos_fields = [
            "company_overview",
            "business_operations",
            "decision_makers",
            "workflow_analysis",
            "bottleneck_analysis",
            "ai_opportunity_analysis",
            "recommended_digital_employee",
            "roi_estimate",
        ]
        for field in dos_fields:
            assert field in report, f"Missing DoS field: {field}"
            value = report[field]
            assert value, f"DoS field '{field}' is empty"

    @patch("src.workflows.stage_10_report._persist_report", return_value=REPORT_ID)
    @patch("src.reports.report_builder._fetch_many")
    def test_stage_10_markdown_contains_all_section_headers(self, mock_fetch_many, _mock_persist):
        """Rendered Markdown contains headings for all 8 DoS sections plus evidence index."""
        from src.workflows.stage_10_report import compile_report

        mock_fetch_many.side_effect = _make_fetch_many(
            [dm["id"] for dm in DECISION_MAKERS_RAW],
            [bn["id"] for bn in BOTTLENECKS_RAW],
            [op["id"] for op in OPPORTUNITIES_RAW],
            [roi["id"] for roi in ROI_ESTIMATES_RAW],
        )

        result = compile_report(
            assignment_id=ASSIGNMENT_ID,
            company_id=COMPANY_ID,
            qualified_company=QUALIFIED_COMPANY,
            business_profile=BUSINESS_PROFILE,
            decision_maker_ids=[dm["id"] for dm in DECISION_MAKERS_RAW],
            bottleneck_ids=[bn["id"] for bn in BOTTLENECKS_RAW],
            opportunity_ids=[op["id"] for op in OPPORTUNITIES_RAW],
            roi_estimate_ids=[roi["id"] for roi in ROI_ESTIMATES_RAW],
            executive_summary=EXECUTIVE_SUMMARY,
            personalized_outreach_insights=OUTREACH_INSIGHTS,
            workflow_analysis=WORKFLOW_ANALYSIS,
            persist=True,
        )

        md = result["markdown"]
        expected_headings = [
            "## 1. Company Overview",
            "## 2. Business Operations",
            "## 3. Decision Makers",
            "## 4. Workflow Analysis",
            "## 5. Bottleneck Analysis",
            "## 6. AI Opportunity Analysis",
            "## 7. Recommended Digital Employee",
            "## 8. ROI Estimate",
            "## 10. Evidence Index",
        ]
        for heading in expected_headings:
            assert heading in md, f"Missing Markdown heading: '{heading}'"

    @patch("src.workflows.stage_10_report._persist_report", return_value=REPORT_ID)
    @patch("src.reports.report_builder._fetch_many")
    def test_stage_10_overall_confidence_is_positive(self, mock_fetch_many, _mock_persist):
        """Overall confidence score should be > 0 when entities carry confidence values."""
        from src.workflows.stage_10_report import compile_report

        mock_fetch_many.side_effect = _make_fetch_many(
            [dm["id"] for dm in DECISION_MAKERS_RAW],
            [bn["id"] for bn in BOTTLENECKS_RAW],
            [op["id"] for op in OPPORTUNITIES_RAW],
            [roi["id"] for roi in ROI_ESTIMATES_RAW],
        )

        result = compile_report(
            assignment_id=ASSIGNMENT_ID,
            company_id=COMPANY_ID,
            qualified_company=QUALIFIED_COMPANY,
            business_profile=BUSINESS_PROFILE,
            decision_maker_ids=[dm["id"] for dm in DECISION_MAKERS_RAW],
            bottleneck_ids=[bn["id"] for bn in BOTTLENECKS_RAW],
            opportunity_ids=[op["id"] for op in OPPORTUNITIES_RAW],
            roi_estimate_ids=[roi["id"] for roi in ROI_ESTIMATES_RAW],
            executive_summary=EXECUTIVE_SUMMARY,
            personalized_outreach_insights=OUTREACH_INSIGHTS,
            workflow_analysis=WORKFLOW_ANALYSIS,
            persist=True,
        )

        assert result["report"]["overall_confidence_score"] > 0.0

    @patch("src.workflows.stage_10_report._persist_report", return_value=REPORT_ID)
    @patch("src.reports.report_builder._fetch_many")
    def test_stage_10_needs_validation_when_missing_decision_makers(
        self, mock_fetch_many, _mock_persist
    ):
        """completion_status=needs_validation when decision makers list is empty (9/10 criteria)."""
        from src.workflows.stage_10_report import compile_report

        def _fetch_no_dm(table, ids):
            if table == "decision_maker_profiles":
                return []
            return _make_fetch_many([], [], [], [])(table, ids)

        mock_fetch_many.side_effect = _fetch_no_dm

        result = compile_report(
            assignment_id=ASSIGNMENT_ID,
            company_id=COMPANY_ID,
            qualified_company=QUALIFIED_COMPANY,
            business_profile=BUSINESS_PROFILE,
            decision_maker_ids=[],
            bottleneck_ids=[bn["id"] for bn in BOTTLENECKS_RAW],
            opportunity_ids=[op["id"] for op in OPPORTUNITIES_RAW],
            roi_estimate_ids=[roi["id"] for roi in ROI_ESTIMATES_RAW],
            executive_summary=EXECUTIVE_SUMMARY,
            personalized_outreach_insights=OUTREACH_INSIGHTS,
            workflow_analysis=WORKFLOW_ANALYSIS,
            persist=True,
        )

        assert result["completion_status"] in ("needs_validation", "incomplete")
        assert result["doc_results"]["at_least_one_decision_maker"] is False
