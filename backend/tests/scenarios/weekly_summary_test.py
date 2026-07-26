"""Weekly Summary scenario test for BDS-001.

Verifies that build_weekly_summary:
  - Covers all completed reports for the week
  - Has ≥1 methodology_improvements entry
  - Has a populated icp_quality_assessment (≥20 chars)
  - Includes failed discovery with reason when applicable
  - Produces a valid weekly-summary-output payload

Run with:
    pytest tests/scenarios/weekly_summary_test.py -v
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Fixtures — 3 completed reports + 1 failed for the same week
# ---------------------------------------------------------------------------

WEEK_START = "2026-07-14"
WEEK_END = "2026-07-18"

_NOW = datetime.now(timezone.utc).isoformat()

REPORT_ROWS = [
    {
        "report_id": str(uuid.uuid4()),
        "assignment_id": str(uuid.uuid4()),
        "completion_status": "complete",
        "overall_confidence_score": 0.82,
        "generated_at": _NOW,
        "report_data": json.dumps({
            "company_overview": {"company_name": "Nexaris Legal Ltd", "industry": "legal"},
            "bottleneck_analysis": {"bottlenecks": [{"bottleneck_category": "administrative_overhead"}]},
            "ai_opportunity_analysis": {"opportunities": [{"recommended_capability": "Contract intake triage"}]},
        }),
    },
    {
        "report_id": str(uuid.uuid4()),
        "assignment_id": str(uuid.uuid4()),
        "completion_status": "complete",
        "overall_confidence_score": 0.71,
        "generated_at": _NOW,
        "report_data": json.dumps({
            "company_overview": {"company_name": "GreenPath Logistics", "industry": "logistics"},
            "bottleneck_analysis": {"bottlenecks": [{"bottleneck_category": "manual_routing"}]},
            "ai_opportunity_analysis": {"opportunities": [{"recommended_capability": "Shipment routing automation"}]},
        }),
    },
    {
        "report_id": str(uuid.uuid4()),
        "assignment_id": str(uuid.uuid4()),
        "completion_status": "complete",
        "overall_confidence_score": 0.65,
        "generated_at": _NOW,
        "report_data": json.dumps({
            "company_overview": {"company_name": "BlueRidge Accounting", "industry": "finance"},
            "bottleneck_analysis": {"bottlenecks": [{"bottleneck_category": "data_entry_errors"}]},
            "ai_opportunity_analysis": {"opportunities": []},
        }),
    },
    {
        "report_id": str(uuid.uuid4()),
        "assignment_id": str(uuid.uuid4()),
        "completion_status": "incomplete",
        "overall_confidence_score": 0.0,
        "generated_at": _NOW,
        "report_data": json.dumps({
            "company_overview": {"company_name": "Ghostly Ventures Ltd", "industry": "consulting"},
            "bottleneck_analysis": {},
            "ai_opportunity_analysis": {},
        }),
    },
]

CLAUDE_INSIGHTS_RESPONSE = json.dumps({
    "methodology_improvements": [
        "Add site:linkedin.com/company filters when headcount data conflicts with official website",
        "For logistics sector companies, prioritise Companies House filings for revenue data",
    ],
    "icp_quality_assessment": (
        "This week's ICP performed well for legal and logistics sectors (high qualification rate). "
        "Finance sector companies showed lower confidence due to limited public financial data. "
        "ICP size filter (50-500 employees) correctly excluded micro-enterprises."
    ),
    "learning_updates": [
        "Legal sector companies with 'Ltd' suffix commonly use Clio or similar practice management software",
        "Logistics companies citing 'same-day delivery' consistently have manual routing bottlenecks",
    ],
    "top_bottleneck_categories": ["administrative_overhead", "manual_routing", "data_entry_errors"],
    "top_opportunity_types": ["Contract intake triage", "Shipment routing automation"],
    "trends_summary": (
        "Legal and logistics sectors showed strong AI opportunity fit this week. "
        "The one failed discovery (Ghostly Ventures) had no public web presence — "
        "consider adding a web-presence check to Stage 2 to disqualify earlier."
    ),
})


def _make_cursor_mock(report_rows, assignments=4, escalation_rows=None, bn_rows=None, opp_rows=None):
    """Return a cursor mock that returns fixture data for each sequential query."""
    escalation_rows = escalation_rows or [
        ("conflicting_evidence", True),
        ("decision_maker_not_found", False),
    ]
    bn_rows = bn_rows or [
        ("administrative_overhead",), ("manual_routing",), ("data_entry_errors",),
    ]
    opp_rows = opp_rows or [
        ("Contract intake triage",), ("Shipment routing automation",),
    ]

    mock_cursor = MagicMock()
    # Sequence of fetchall / fetchone calls in order of SQL queries in aggregate_weekly_data
    mock_cursor.fetchall.side_effect = [
        # query 1: business_discovery_reports
        [tuple(r.values()) for r in report_rows],
        # query 3: escalations
        escalation_rows,
        # query 4: bottleneck_categories
        bn_rows,
        # query 5: opportunity_types
        opp_rows,
    ]
    # query 2: assignments_received (COUNT)
    mock_cursor.fetchone.return_value = (assignments,)
    mock_cursor.description = [
        type("col", (), {"__getitem__": lambda s, i: k})()
        for k in list(report_rows[0].keys())
    ]
    # Patch description to return correct column names
    mock_cursor.description = [(k,) for k in report_rows[0].keys()]

    mock_cursor.__enter__ = lambda s: s
    mock_cursor.__exit__ = MagicMock(return_value=False)
    return mock_cursor


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestWeeklySummaryScenario:

    def _make_mocked_aggregated(self) -> dict:
        """Return a pre-built aggregated dict (bypasses DB)."""
        return {
            "week_start": WEEK_START,
            "week_end": WEEK_END,
            "productivity": {
                "companies_researched": 4,
                "reports_completed": 3,
                "reports_failed": 1,
                "assignments_received": 4,
            },
            "quality": {
                "average_confidence_score": 0.7267,
                "reports_below_confidence_threshold": 0,
                "evidence_coverage_rate": 1.0,
            },
            "industries_covered": ["finance", "legal", "logistics"],
            "top_bottleneck_categories": ["administrative_overhead", "manual_routing", "data_entry_errors"],
            "top_opportunity_types": ["Contract intake triage", "Shipment routing automation"],
            "escalation_summary": {
                "total_escalations": 2,
                "by_reason_code": {"conflicting_evidence": 1, "decision_maker_not_found": 1},
                "resolved": 1,
                "pending": 1,
            },
            "failed_discovery_analysis": [
                {
                    "assignment_id": str(uuid.uuid4()),
                    "company_name": "Ghostly Ventures Ltd",
                    "failure_reason": "incomplete",
                }
            ],
            "reports": [
                {
                    "company_name": "Nexaris Legal Ltd",
                    "industry": "legal",
                    "completion_status": "complete",
                    "overall_confidence_score": 0.82,
                    "bottleneck_categories": ["administrative_overhead"],
                    "opportunity_types": ["Contract intake triage"],
                    "failed_reason": None,
                },
                {
                    "company_name": "GreenPath Logistics",
                    "industry": "logistics",
                    "completion_status": "complete",
                    "overall_confidence_score": 0.71,
                    "bottleneck_categories": ["manual_routing"],
                    "opportunity_types": ["Shipment routing automation"],
                    "failed_reason": None,
                },
                {
                    "company_name": "BlueRidge Accounting",
                    "industry": "finance",
                    "completion_status": "complete",
                    "overall_confidence_score": 0.65,
                    "bottleneck_categories": ["data_entry_errors"],
                    "opportunity_types": [],
                    "failed_reason": None,
                },
                {
                    "company_name": "Ghostly Ventures Ltd",
                    "industry": "consulting",
                    "completion_status": "incomplete",
                    "overall_confidence_score": 0.0,
                    "bottleneck_categories": [],
                    "opportunity_types": [],
                    "failed_reason": "incomplete",
                },
            ],
        }

    @patch("src.reports.weekly_builder.WeeklySummaryRepository")
    @patch("src.reports.weekly_builder._call_claude_for_analysis")
    @patch("src.reports.weekly_builder.aggregate_weekly_data")
    def test_summary_covers_all_three_completed_reports(
        self, mock_aggregate, mock_claude_call, mock_repo_cls
    ):
        """WeeklyDiscoverySummary.productivity.reports_completed == 3."""
        from src.reports.weekly_builder import build_weekly_summary
        from src.config import Config

        mock_aggregate.return_value = self._make_mocked_aggregated()
        mock_claude_call.return_value = json.loads(CLAUDE_INSIGHTS_RESPONSE)

        mock_repo = MagicMock()
        mock_repo.create.return_value = {"id": str(uuid.uuid4())}
        mock_repo_cls.return_value = mock_repo

        result = build_weekly_summary(
            week_start=WEEK_START,
            week_end=WEEK_END,
            config=MagicMock(spec=Config),
            summary_repo=mock_repo,
        )

        assert result["status"] == "success"
        summary = result["summary"]
        assert summary["productivity"]["reports_completed"] == 3
        assert summary["productivity"]["companies_researched"] == 4

    @patch("src.reports.weekly_builder.WeeklySummaryRepository")
    @patch("src.reports.weekly_builder._call_claude_for_analysis")
    @patch("src.reports.weekly_builder.aggregate_weekly_data")
    def test_methodology_improvements_has_at_least_one_entry(
        self, mock_aggregate, mock_claude_call, mock_repo_cls
    ):
        """methodology_improvements must have ≥1 entry (contract minItems: 1)."""
        from src.reports.weekly_builder import build_weekly_summary
        from src.config import Config

        mock_aggregate.return_value = self._make_mocked_aggregated()
        mock_claude_call.return_value = json.loads(CLAUDE_INSIGHTS_RESPONSE)

        mock_repo = MagicMock()
        mock_repo.create.return_value = {"id": str(uuid.uuid4())}
        mock_repo_cls.return_value = mock_repo

        result = build_weekly_summary(
            week_start=WEEK_START,
            week_end=WEEK_END,
            config=MagicMock(spec=Config),
            summary_repo=mock_repo,
        )

        improvements = result["summary"].get("methodology_improvements", [])
        assert len(improvements) >= 1, "Weekly summary must have at least 1 methodology_improvement"

    @patch("src.reports.weekly_builder.WeeklySummaryRepository")
    @patch("src.reports.weekly_builder._call_claude_for_analysis")
    @patch("src.reports.weekly_builder.aggregate_weekly_data")
    def test_icp_quality_assessment_is_populated(
        self, mock_aggregate, mock_claude_call, mock_repo_cls
    ):
        """icp_quality_assessment must be ≥20 characters (contract minLength: 20)."""
        from src.reports.weekly_builder import build_weekly_summary
        from src.config import Config

        mock_aggregate.return_value = self._make_mocked_aggregated()
        mock_claude_call.return_value = json.loads(CLAUDE_INSIGHTS_RESPONSE)

        mock_repo = MagicMock()
        mock_repo.create.return_value = {"id": str(uuid.uuid4())}
        mock_repo_cls.return_value = mock_repo

        result = build_weekly_summary(
            week_start=WEEK_START,
            week_end=WEEK_END,
            config=MagicMock(spec=Config),
            summary_repo=mock_repo,
        )

        assessment = result["summary"].get("icp_quality_assessment", "")
        assert len(assessment) >= 20, \
            f"icp_quality_assessment must be ≥20 chars, got: {len(assessment)}"

    @patch("src.reports.weekly_builder.WeeklySummaryRepository")
    @patch("src.reports.weekly_builder._call_claude_for_analysis")
    @patch("src.reports.weekly_builder.aggregate_weekly_data")
    def test_failed_discovery_included_with_reason(
        self, mock_aggregate, mock_claude_call, mock_repo_cls
    ):
        """failed_discovery_analysis includes the 1 incomplete discovery with a reason."""
        from src.reports.weekly_builder import build_weekly_summary
        from src.config import Config

        mock_aggregate.return_value = self._make_mocked_aggregated()
        mock_claude_call.return_value = json.loads(CLAUDE_INSIGHTS_RESPONSE)

        mock_repo = MagicMock()
        mock_repo.create.return_value = {"id": str(uuid.uuid4())}
        mock_repo_cls.return_value = mock_repo

        result = build_weekly_summary(
            week_start=WEEK_START,
            week_end=WEEK_END,
            config=MagicMock(spec=Config),
            summary_repo=mock_repo,
        )

        failed = result["summary"].get("failed_discovery_analysis", [])
        assert len(failed) >= 1, "Failed discovery analysis must be present"
        assert failed[0]["company_name"] == "Ghostly Ventures Ltd"
        assert failed[0]["failure_reason"], "failure_reason must be populated"

    @patch("src.reports.weekly_builder.WeeklySummaryRepository")
    @patch("src.reports.weekly_builder._call_claude_for_analysis")
    @patch("src.reports.weekly_builder.aggregate_weekly_data")
    def test_summary_payload_validates_against_contract(
        self, mock_aggregate, mock_claude_call, mock_repo_cls
    ):
        """The assembled payload must pass jsonschema validation against weekly-summary-output.json."""
        import jsonschema
        from pathlib import Path
        from src.reports.weekly_builder import build_weekly_summary
        from src.config import Config

        mock_aggregate.return_value = self._make_mocked_aggregated()
        mock_claude_call.return_value = json.loads(CLAUDE_INSIGHTS_RESPONSE)

        mock_repo = MagicMock()
        mock_repo.create.return_value = {"id": str(uuid.uuid4())}
        mock_repo_cls.return_value = mock_repo

        result = build_weekly_summary(
            week_start=WEEK_START,
            week_end=WEEK_END,
            config=MagicMock(spec=Config),
            summary_repo=mock_repo,
        )

        schema_path = Path("src/schemas/weekly-summary.schema.json")
        schema = json.loads(schema_path.read_text(encoding="utf-8"))

        # Should not raise
        jsonschema.validate(instance=result["summary"], schema=schema)

    @patch("src.reports.weekly_builder.WeeklySummaryRepository")
    @patch("src.reports.weekly_builder._call_claude_for_analysis")
    @patch("src.reports.weekly_builder.aggregate_weekly_data")
    def test_markdown_output_is_returned(
        self, mock_aggregate, mock_claude_call, mock_repo_cls
    ):
        """build_weekly_summary returns a non-empty Markdown string for Sales Manager."""
        from src.reports.weekly_builder import build_weekly_summary
        from src.config import Config

        mock_aggregate.return_value = self._make_mocked_aggregated()
        mock_claude_call.return_value = json.loads(CLAUDE_INSIGHTS_RESPONSE)

        mock_repo = MagicMock()
        mock_repo.create.return_value = {"id": str(uuid.uuid4())}
        mock_repo_cls.return_value = mock_repo

        result = build_weekly_summary(
            week_start=WEEK_START,
            week_end=WEEK_END,
            config=MagicMock(spec=Config),
            summary_repo=mock_repo,
        )

        assert "markdown" in result
        md = result["markdown"]
        assert "Weekly Discovery Summary" in md
        assert "Methodology Improvements" in md
        assert "ICP Quality Assessment" in md
