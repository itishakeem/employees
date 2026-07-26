"""Unit tests for JSON schema validation — BDS-001.

Tests all 4 contracts with both valid and invalid payloads.

Run with:
    pytest tests/unit/test_schemas.py -v
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path

import jsonschema
import pytest

_SCHEMA_DIR = Path("src/schemas")


def _load(name: str) -> dict:
    return json.loads((_SCHEMA_DIR / name).read_text(encoding="utf-8"))


def _validate(schema: dict, payload: dict) -> None:
    jsonschema.validate(instance=payload, schema=schema)


def _assert_invalid(schema: dict, payload: dict) -> None:
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=payload, schema=schema)


# ---------------------------------------------------------------------------
# Contract 1: assignment-input.json
# ---------------------------------------------------------------------------

class TestAssignmentInputSchema:
    schema = _load("assignment-input.schema.json")

    def test_valid_minimal_payload(self):
        _validate(self.schema, {
            "target_industry": "Legal",
            "geographic_region": "United Kingdom",
            "icp_id": str(uuid.uuid4()),
            "research_objective": "Identify legal SMEs with manual intake workflows",
            "sales_manager_id": "sm-001",
        })

    def test_missing_required_company_name_is_invalid(self):
        _assert_invalid(self.schema, {
            "company_domain": "nexarislegal.co.uk",
            "icp_id": str(uuid.uuid4()),
            "requested_by": "Sales Manager",
        })

    def test_missing_icp_id_is_invalid(self):
        _assert_invalid(self.schema, {
            "company_name": "Nexaris Legal Ltd",
            "company_domain": "nexarislegal.co.uk",
            "requested_by": "Sales Manager",
        })

    def test_extra_fields_rejected_if_additionalproperties_false(self):
        schema = self.schema
        if schema.get("additionalProperties") is False:
            _assert_invalid(schema, {
                "company_name": "A",
                "company_domain": "a.co.uk",
                "icp_id": str(uuid.uuid4()),
                "requested_by": "SM",
                "rogue_field": "bad",
            })


# ---------------------------------------------------------------------------
# Contract 2: business-discovery-report-output.json
# ---------------------------------------------------------------------------

class TestBusinessDiscoveryReportSchema:
    schema = _load("business-discovery-report.schema.json")

    def _citation(self) -> dict:
        return {
            "url": "https://nexarislegal.co.uk",
            "title": "Nexaris Legal - Official Website",
            "retrieved_at": "2026-07-18T12:00:00Z",
            "source_type": "official_site",
            "recency_months": 1,
        }

    def _valid_report(self) -> dict:
        return {
            "report_id": str(uuid.uuid4()),
            "assignment_id": str(uuid.uuid4()),
            "company_overview": {
                "company_name": "Nexaris Legal Ltd",
                "company_domain": "nexarislegal.co.uk",
                "industry": "legal",
                "products_services": ["Legal consultancy"],
                "revenue_model": "B2B retainer",
                "customer_segments": ["SME"],
                "company_size_estimate": "50-100",
                "growth_stage": "established",
            },
            "business_operations": {
                "workflow_summary": "Manual intake process",
                "customer_journey_summary": "Enquiry → matter → invoice",
                "communication_methods": ["Email"],
                "administrative_processes": ["Manual billing"],
            },
            "decision_makers": [],
            "workflow_analysis": {
                "manual_workflows": ["Manual appointment booking via phone"],
                "repetitive_processes": ["Weekly billing reconciliation"],
                "evidence_sources": [self._citation()],
                "confidence_score": 0.7,
            },
            "bottleneck_analysis": [],
            "ai_opportunity_analysis": [],
            "recommended_digital_employee": {
                "not_applicable": True,
            },
            "roi_estimate": {
                "confidence_score": 0.5,
            },
            "executive_summary": "Nexaris Legal Ltd is a legal SME with significant manual workflow overhead and strong AI adoption potential.",
            "personalized_outreach_insights": "Target the operations director with AI workflow automation messaging.",
            "overall_confidence_score": 0.65,
            "completion_status": "complete",
            "evidence_index": [self._citation()],
            "generated_at": "2026-07-18T12:00:00Z",
        }

    def test_valid_complete_report(self):
        _validate(self.schema, self._valid_report())

    def test_missing_report_id_invalid(self):
        r = self._valid_report()
        del r["report_id"]
        _assert_invalid(self.schema, r)

    def test_invalid_completion_status_rejected(self):
        r = self._valid_report()
        r["completion_status"] = "done"  # not in enum
        _assert_invalid(self.schema, r)

    def test_overall_confidence_out_of_range_rejected(self):
        r = self._valid_report()
        r["overall_confidence_score"] = 1.5
        _assert_invalid(self.schema, r)


# ---------------------------------------------------------------------------
# Contract 3: escalation-notification.json
# ---------------------------------------------------------------------------

class TestEscalationNotificationSchema:
    schema = _load("escalation-notification.schema.json")

    def _valid_payload(self) -> dict:
        return {
            "escalation_id": str(uuid.uuid4()),
            "assignment_id": str(uuid.uuid4()),
            "company_name": "Acme Healthcare Ltd",
            "stage_at_escalation": "research",
            "reason_code": "conflicting_evidence",
            "evidence_summary": "Two sources conflict on headcount.",
            "required_action": "provide_information",
            "notified_at": "2026-07-18T14:30:00Z",
        }

    def test_valid_minimal_payload(self):
        _validate(self.schema, self._valid_payload())

    def test_invalid_reason_code_rejected(self):
        p = self._valid_payload()
        p["reason_code"] = "made_up_reason"
        _assert_invalid(self.schema, p)

    def test_invalid_stage_rejected(self):
        p = self._valid_payload()
        p["stage_at_escalation"] = "stage_eleven"
        _assert_invalid(self.schema, p)

    def test_invalid_required_action_rejected(self):
        p = self._valid_payload()
        p["required_action"] = "ignore"
        _assert_invalid(self.schema, p)

    def test_confidence_score_out_of_range_rejected(self):
        p = self._valid_payload()
        p["confidence_score"] = 2.0
        _assert_invalid(self.schema, p)

    def test_missing_notified_at_rejected(self):
        p = self._valid_payload()
        del p["notified_at"]
        _assert_invalid(self.schema, p)

    def test_all_valid_reason_codes_accepted(self):
        valid_codes = [
            "conflicting_evidence",
            "decision_maker_not_found",
            "high_value_enterprise_opportunity",
            "legal_compliance_uncertainty",
            "confidence_below_threshold",
            "information_unverifiable",
            "strategy_requires_human_judgment",
            "no_public_information_available",
        ]
        for code in valid_codes:
            p = self._valid_payload()
            p["reason_code"] = code
            _validate(self.schema, p)

    def test_all_valid_required_actions_accepted(self):
        for action in ["confirm", "override", "provide_information", "close"]:
            p = self._valid_payload()
            p["required_action"] = action
            _validate(self.schema, p)


# ---------------------------------------------------------------------------
# Contract 4: weekly-summary-output.json
# ---------------------------------------------------------------------------

class TestWeeklySummarySchema:
    schema = _load("weekly-summary.schema.json")

    def _valid_summary(self) -> dict:
        return {
            "summary_id": str(uuid.uuid4()),
            "week_start": "2026-07-14",
            "week_end": "2026-07-18",
            "productivity": {
                "companies_researched": 5,
                "reports_completed": 4,
                "reports_failed": 1,
                "assignments_received": 6,
            },
            "quality": {
                "average_confidence_score": 0.73,
            },
            "industries_covered": ["legal", "logistics"],
            "escalation_summary": {
                "total_escalations": 2,
            },
            "methodology_improvements": [
                "Prioritise Companies House for UK headcount verification"
            ],
            "icp_quality_assessment": "ICP performed well this week with 80% qualification rate.",
            "generated_at": "2026-07-18T17:00:00Z",
        }

    def test_valid_minimal_summary(self):
        _validate(self.schema, self._valid_summary())

    def test_missing_methodology_improvements_invalid(self):
        s = self._valid_summary()
        del s["methodology_improvements"]
        _assert_invalid(self.schema, s)

    def test_empty_methodology_improvements_invalid(self):
        s = self._valid_summary()
        s["methodology_improvements"] = []  # minItems: 1
        _assert_invalid(self.schema, s)

    def test_short_icp_quality_assessment_invalid(self):
        s = self._valid_summary()
        s["icp_quality_assessment"] = "Too short"  # < 20 chars
        _assert_invalid(self.schema, s)

    def test_missing_summary_id_invalid(self):
        s = self._valid_summary()
        del s["summary_id"]
        _assert_invalid(self.schema, s)

    def test_average_confidence_out_of_range_invalid(self):
        s = self._valid_summary()
        s["quality"]["average_confidence_score"] = -0.1
        _assert_invalid(self.schema, s)

    def test_negative_productivity_counts_invalid(self):
        s = self._valid_summary()
        s["productivity"]["reports_completed"] = -1
        _assert_invalid(self.schema, s)
