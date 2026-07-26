"""Contract validation tests — SDR-002 JSON schema contracts.

Validates all 4 contract schemas against representative sample data using jsonschema.
These are pure unit tests — no DB or API key required.

Contracts tested:
  - outreach-campaign-input.json      (POST /api/outreach/campaigns)
  - outreach-campaign-output.json     (GET /api/outreach/campaigns/{id})
  - approval-decision-request.json    (POST /api/outreach/campaigns/{id}/messages/{msg_id}/{action})
  - crm-activity-record-output.json   (GET /api/outreach/campaigns/{id}/crm)

Run:
    pytest tests/sdr/contract/test_contracts.py -v
    pip install jsonschema if not present
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

try:
    import jsonschema
    from jsonschema import validate, ValidationError
    _JSONSCHEMA_AVAILABLE = True
except ImportError:
    _JSONSCHEMA_AVAILABLE = False

pytestmark = pytest.mark.skipif(
    not _JSONSCHEMA_AVAILABLE,
    reason="jsonschema not installed — run: pip install jsonschema",
)

_CONTRACTS_DIR = (
    Path(__file__).parent.parent.parent.parent.parent
    / "specs" / "contracts"
)


def _load_schema(filename: str) -> dict:
    path = _CONTRACTS_DIR / filename
    if not path.exists():
        pytest.skip(f"Contract file not found: {path}")
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


# ---------------------------------------------------------------------------
# Contract 1: outreach-campaign-input
# ---------------------------------------------------------------------------

class TestOutreachCampaignInput:
    schema = None

    @pytest.fixture(autouse=True)
    def load(self):
        TestOutreachCampaignInput.schema = _load_schema("outreach-campaign-input.json")

    def test_minimal_valid_payload(self):
        data = {
            "bdr_report_id": "550e8400-e29b-41d4-a716-446655440000",
            "campaign_settings": {
                "tone": "professional",
                "meeting_booking_url": "https://cal.technova.ai/book",
            },
        }
        validate(instance=data, schema=self.schema)

    def test_all_optional_fields_valid(self):
        data = {
            "bdr_report_id": "550e8400-e29b-41d4-a716-446655440000",
            "decision_maker_override": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
            "campaign_settings": {
                "tone": "friendly",
                "meeting_booking_url": "https://cal.technova.ai/book",
                "confidence_threshold_override": 70,
                "channels": ["email", "linkedin"],
                "icp_definition_id": "a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11",
                "offer_library_version": "1.0",
                "outreach_rules": ["Do not mention competitor pricing."],
            },
        }
        validate(instance=data, schema=self.schema)

    def test_missing_bdr_report_id_fails(self):
        data = {
            "campaign_settings": {
                "tone": "professional",
                "meeting_booking_url": "https://cal.technova.ai/book",
            },
        }
        with pytest.raises(ValidationError):
            validate(instance=data, schema=self.schema)

    def test_missing_campaign_settings_fails(self):
        data = {"bdr_report_id": "550e8400-e29b-41d4-a716-446655440000"}
        with pytest.raises(ValidationError):
            validate(instance=data, schema=self.schema)

    def test_invalid_tone_fails(self):
        data = {
            "bdr_report_id": "550e8400-e29b-41d4-a716-446655440000",
            "campaign_settings": {
                "tone": "aggressive",
                "meeting_booking_url": "https://cal.technova.ai/book",
            },
        }
        with pytest.raises(ValidationError):
            validate(instance=data, schema=self.schema)


# ---------------------------------------------------------------------------
# Contract 2: outreach-campaign-output
# ---------------------------------------------------------------------------

class TestOutreachCampaignOutput:
    schema = None

    @pytest.fixture(autouse=True)
    def load(self):
        TestOutreachCampaignOutput.schema = _load_schema("outreach-campaign-output.json")

    def test_minimal_valid_output(self):
        data = {
            "id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
            "bdr_report_id": "550e8400-e29b-41d4-a716-446655440000",
            "company_name": "Meridian Logistics Pty Ltd",
            "status": "pending_approval",
            "outreach_confidence_score": 78,
            "messages": [],
            "sequence": None,
            "created_at": "2026-07-21T10:30:00Z",
        }
        validate(instance=data, schema=self.schema)

    def test_full_output_with_messages(self):
        data = {
            "id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
            "bdr_report_id": "550e8400-e29b-41d4-a716-446655440000",
            "company_name": "Meridian Logistics Pty Ltd",
            "status": "ready_to_send",
            "outreach_confidence_score": 82,
            "escalation_reason": None,
            "messages": [
                {
                    "id": "a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11",
                    "message_type": "cold_email",
                    "channel": "email",
                    "sequence_position": None,
                    "content": {"subject": "Test", "opening": "Hi Karen,"},
                    "rendered_body": "Hi Karen, ...",
                    "approval_status": "approved",
                    "outreach_confidence_score": 82,
                    "generation_attempts": 1,
                }
            ],
            "sequence": {
                "schedule": [
                    {"step": 0, "message_type": "cold_email", "recommended_send_day": 0},
                    {"step": 1, "message_type": "email_followup_1", "recommended_send_day": 3},
                ],
                "current_step": 0,
            },
            "created_at": "2026-07-21T10:30:00Z",
            "updated_at": "2026-07-21T10:45:00Z",
        }
        validate(instance=data, schema=self.schema)

    def test_null_confidence_score_valid(self):
        data = {
            "id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
            "bdr_report_id": "550e8400-e29b-41d4-a716-446655440000",
            "company_name": "Test Co",
            "status": "generating",
            "outreach_confidence_score": None,
            "messages": [],
            "sequence": None,
            "created_at": "2026-07-21T10:30:00Z",
        }
        validate(instance=data, schema=self.schema)

    def test_invalid_status_fails(self):
        data = {
            "id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
            "bdr_report_id": "550e8400-e29b-41d4-a716-446655440000",
            "company_name": "Test Co",
            "status": "unknown_status",
            "outreach_confidence_score": None,
            "messages": [],
            "sequence": None,
            "created_at": "2026-07-21T10:30:00Z",
        }
        with pytest.raises(ValidationError):
            validate(instance=data, schema=self.schema)

    def test_required_fields_present(self):
        schema = self.schema
        required = set(schema.get("required", []))
        assert "id" in required
        assert "bdr_report_id" in required
        assert "company_name" in required
        assert "status" in required
        assert "outreach_confidence_score" in required
        assert "messages" in required
        assert "sequence" in required
        assert "created_at" in required


# ---------------------------------------------------------------------------
# Contract 3: approval-decision-request
# ---------------------------------------------------------------------------

class TestApprovalDecisionRequest:
    schema = None

    @pytest.fixture(autouse=True)
    def load(self):
        TestApprovalDecisionRequest.schema = _load_schema("approval-decision-request.json")

    def test_approved_decision(self):
        validate(instance={"decision": "approved"}, schema=self.schema)

    def test_rejected_with_notes(self):
        validate(
            instance={"decision": "rejected", "notes": "Company is already a client."},
            schema=self.schema,
        )

    def test_regenerated_decision(self):
        validate(instance={"decision": "regenerated"}, schema=self.schema)

    def test_edited_with_content(self):
        data = {
            "decision": "edited",
            "edited_content": {
                "subject": "Revised subject",
                "opening": "Hi Karen,",
            },
        }
        validate(instance=data, schema=self.schema)

    def test_invalid_decision_value_fails(self):
        with pytest.raises(ValidationError):
            validate(instance={"decision": "skipped"}, schema=self.schema)

    def test_missing_decision_fails(self):
        with pytest.raises(ValidationError):
            validate(instance={"notes": "No decision provided"}, schema=self.schema)

    def test_all_valid_decision_values(self):
        for decision in ("approved", "edited", "rejected", "regenerated"):
            payload = {"decision": decision}
            if decision == "edited":
                payload["edited_content"] = {"subject": "test"}
            validate(instance=payload, schema=self.schema)


# ---------------------------------------------------------------------------
# Contract 4: crm-activity-record-output
# ---------------------------------------------------------------------------

class TestCRMActivityRecordOutput:
    schema = None

    @pytest.fixture(autouse=True)
    def load(self):
        TestCRMActivityRecordOutput.schema = _load_schema("crm-activity-record-output.json")

    def test_minimal_valid_record(self):
        data = {
            "id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
            "campaign_id": "550e8400-e29b-41d4-a716-446655440000",
            "company_name": "Meridian Logistics Pty Ltd",
            "channels_used": ["email", "linkedin"],
            "message_types_generated": ["cold_email", "linkedin_connection"],
            "outreach_summary": "Personalized outreach for Meridian Logistics targeting Karen Wu.",
            "approval_status": "pending_approval",
            "send_status": "pending",
            "meeting_booked": False,
            "created_at": "2026-07-21T10:30:00Z",
        }
        validate(instance=data, schema=self.schema)

    def test_full_record_from_spec_example(self):
        data = {
            "id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
            "campaign_id": "550e8400-e29b-41d4-a716-446655440000",
            "company_name": "Acme Corp",
            "company_industry": "Manufacturing",
            "decision_maker_name": "Sarah Thompson",
            "decision_maker_role": "Head of Finance",
            "decision_maker_email": "s.thompson@acmecorp.com",
            "decision_maker_linkedin": "https://linkedin.com/in/sarah-thompson-acme",
            "channels_used": ["email", "linkedin"],
            "message_types_generated": [
                "cold_email", "linkedin_connection", "linkedin_followup",
                "email_followup_1", "email_followup_2", "email_breakup", "call_notes",
            ],
            "outreach_summary": (
                "Personalized outreach campaign for Acme Corp targeting Sarah Thompson "
                "(Head of Finance). Primary pain point: manual invoice reconciliation consuming "
                "15hrs/week. Proposed solution: TechNova Data Processing Employee."
            ),
            "primary_bottleneck": "Manual invoice reconciliation consuming ~15 hours per week.",
            "ai_opportunity": "TechNova Data Processing Employee — automated reconciliation.",
            "outreach_confidence_score": 78,
            "approval_status": "ready_to_send",
            "approved_messages_count": 7,
            "send_status": "pending",
            "response_status": None,
            "meeting_booked": False,
            "follow_up_schedule": [
                {"step": 0, "message_type": "cold_email", "recommended_send_day": 0},
                {"step": 1, "message_type": "email_followup_1", "recommended_send_day": 3},
            ],
            "created_at": "2026-07-21T10:30:00Z",
            "updated_at": "2026-07-21T10:45:00Z",
        }
        validate(instance=data, schema=self.schema)

    def test_channels_used_must_have_at_least_one(self):
        data = {
            "id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
            "campaign_id": "550e8400-e29b-41d4-a716-446655440000",
            "company_name": "Test Co",
            "channels_used": [],
            "message_types_generated": ["cold_email"],
            "outreach_summary": "Test summary.",
            "approval_status": "pending_approval",
            "send_status": "pending",
            "meeting_booked": False,
            "created_at": "2026-07-21T10:30:00Z",
        }
        with pytest.raises(ValidationError):
            validate(instance=data, schema=self.schema)

    def test_invalid_send_status_fails(self):
        data = {
            "id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
            "campaign_id": "550e8400-e29b-41d4-a716-446655440000",
            "company_name": "Test Co",
            "channels_used": ["email"],
            "message_types_generated": ["cold_email"],
            "outreach_summary": "Test summary.",
            "approval_status": "pending_approval",
            "send_status": "unknown_status",
            "meeting_booked": False,
            "created_at": "2026-07-21T10:30:00Z",
        }
        with pytest.raises(ValidationError):
            validate(instance=data, schema=self.schema)

    def test_required_fields_present(self):
        required = set(self.schema.get("required", []))
        assert "id" in required
        assert "campaign_id" in required
        assert "company_name" in required
        assert "channels_used" in required
        assert "message_types_generated" in required
        assert "outreach_summary" in required
        assert "approval_status" in required
        assert "send_status" in required
        assert "meeting_booked" in required
        assert "created_at" in required
