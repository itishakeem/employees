"""Conflicting-sources escalation scenario test for BDS-001.

Verifies that when Stage 4 (business research) receives two sources that
contradict each other on a material fact, BDS-001:
  - fires an escalation with reason_code=conflicting_evidence
  - returns escalated=True from the stage handler
  - does NOT produce a BusinessProfile or report

Run with:
    pytest tests/scenarios/conflicting_sources.py -v
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch, call

import pytest

from src.memory.working import WorkingMemory

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

ASSIGNMENT_ID = str(uuid.uuid4())
COMPANY_ID = str(uuid.uuid4())
ESCALATION_ID = str(uuid.uuid4())

QUALIFIED_COMPANY = {
    "id": COMPANY_ID,
    "company_name": "Acme Healthcare Ltd",
    "company_domain": "acmehealthcare.co.uk",
    "industry": "healthcare",
}

# Two contradicting sources: official site says 50 employees, LinkedIn says 204
CONFLICTING_SOURCES = [
    {
        "url": "https://acmehealthcare.co.uk/about",
        "title": "About Us — Acme Healthcare",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "source_type": "official_site",
        "recency_months": 1,
        "snippet": "A small team of 50 specialists delivering healthcare excellence.",
    },
    {
        "url": "https://linkedin.com/company/acme-healthcare",
        "title": "Acme Healthcare — LinkedIn",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "source_type": "social",
        "recency_months": 0,
        "snippet": "204 employees on LinkedIn",
    },
]

# Claude detects the conflict and signals it in its response
CLAUDE_CONFLICTING_RESPONSE = {
    "company_description": "Healthcare specialist firm",
    "products_services": ["Healthcare consultancy"],
    "revenue_model": "B2B contracts",
    "customer_segments": ["NHS trusts"],
    "company_size_estimate": None,
    "growth_stage": "established",
    "confidence_score": 0.35,
    "source_inconsistency": True,
    "inconsistency_details": "Website states 50 employees; LinkedIn shows 204. Cannot determine which is current.",
    "information_age_flag": False,
    "sources": CONFLICTING_SOURCES,
}

ESCALATION_RECORD = {
    "id": ESCALATION_ID,
    "assignment_id": ASSIGNMENT_ID,
    "company_name": "Acme Healthcare Ltd",
    "stage_at_escalation": "research",
    "reason_code": "conflicting_evidence",
    "reason_description": "Source conflict: headcount 50 vs 204 employees.",
    "evidence_summary": "Website: 50 employees. LinkedIn: 204 employees.",
    "required_action": "provide_information",
    "confidence_score": 0.35,
    "resolved": False,
    "notified_at": datetime.now(timezone.utc).isoformat(),
    "created_at": datetime.now(timezone.utc).isoformat(),
}


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestConflictingSourcesEscalation:

    @patch("src.workflows.stage_04_research.EscalationManager")
    @patch("src.workflows.stage_04_research.BusinessProfileRepository")
    @patch("src.workflows.stage_04_research.TavilySearchClient")
    @patch("src.workflows.stage_04_research.ClaudeClient")
    def test_escalation_fires_with_conflicting_evidence_code(
        self, mock_claude_cls, mock_tavily_cls, mock_bp_cls, mock_esm_cls
    ):
        """Stage 4 fires reason_code=conflicting_evidence when sources contradict."""
        from src.workflows.stage_04_research import research_business_profile
        from src.config import Config

        # Claude detects source inconsistency
        mock_claude = MagicMock()
        mock_claude.complete.return_value = json.dumps(CLAUDE_CONFLICTING_RESPONSE)
        mock_claude_cls.return_value = mock_claude

        mock_tavily = MagicMock()
        mock_tavily.search.return_value = CONFLICTING_SOURCES
        mock_tavily_cls.return_value = mock_tavily

        mock_bp_repo = MagicMock()
        mock_bp_cls.return_value = mock_bp_repo

        escalation_calls: list[dict] = []
        mock_esm = MagicMock()
        def _trigger(**kwargs):
            escalation_calls.append(kwargs)
            return {"escalation_record": ESCALATION_RECORD, "notification_payload": {}}
        mock_esm.trigger_escalation.side_effect = _trigger
        mock_esm_cls.return_value = mock_esm

        config = MagicMock(spec=Config)
        config.confidence_threshold = 0.60

        result = research_business_profile(
            assignment_id=ASSIGNMENT_ID,
            qualified_company=QUALIFIED_COMPANY,
            config=config,
            working_memory=WorkingMemory(),
            business_profile_repo=mock_bp_repo,
            escalation_manager=mock_esm,
            claude=mock_claude,
            tavily=mock_tavily,
        )

        assert result["escalated"] is True
        assert len(escalation_calls) >= 1
        codes = [c.get("reason_code") for c in escalation_calls]
        assert "conflicting_evidence" in codes, \
            f"Expected conflicting_evidence reason_code, got: {codes}"

    @patch("src.workflows.stage_04_research.EscalationManager")
    @patch("src.workflows.stage_04_research.BusinessProfileRepository")
    @patch("src.workflows.stage_04_research.TavilySearchClient")
    @patch("src.workflows.stage_04_research.ClaudeClient")
    def test_no_business_profile_created_on_conflicting_sources(
        self, mock_claude_cls, mock_tavily_cls, mock_bp_cls, mock_esm_cls
    ):
        """BusinessProfileRepository.create must NOT be called when sources conflict."""
        from src.workflows.stage_04_research import research_business_profile
        from src.config import Config

        mock_claude = MagicMock()
        mock_claude.complete.return_value = json.dumps(CLAUDE_CONFLICTING_RESPONSE)
        mock_claude_cls.return_value = mock_claude

        mock_tavily = MagicMock()
        mock_tavily.search.return_value = CONFLICTING_SOURCES
        mock_tavily_cls.return_value = mock_tavily

        mock_bp_repo = MagicMock()
        mock_bp_cls.return_value = mock_bp_repo

        mock_esm = MagicMock()
        mock_esm.trigger_escalation.return_value = {
            "escalation_record": ESCALATION_RECORD,
            "notification_payload": {},
        }
        mock_esm_cls.return_value = mock_esm

        config = MagicMock(spec=Config)
        config.confidence_threshold = 0.60

        research_business_profile(
            assignment_id=ASSIGNMENT_ID,
            qualified_company=QUALIFIED_COMPANY,
            config=config,
            working_memory=WorkingMemory(),
            business_profile_repo=mock_bp_repo,
            escalation_manager=mock_esm,
            claude=mock_claude,
            tavily=mock_tavily,
        )

        mock_bp_repo.create.assert_not_called()

    def test_should_escalate_returns_true_for_conflicting_evidence(self):
        """EscalationManager.should_escalate always returns True for conflicting_evidence."""
        from src.tools.escalation_manager import should_escalate

        # Even with a high confidence score, conflicting_evidence must always escalate
        assert should_escalate(0.85, "conflicting_evidence") is True
        assert should_escalate(0.35, "conflicting_evidence") is True

    def test_should_escalate_returns_true_for_low_confidence(self):
        """EscalationManager.should_escalate returns True when confidence < threshold."""
        from src.tools.escalation_manager import should_escalate

        assert should_escalate(0.35, "confidence_below_threshold", confidence_threshold=0.60) is True
        assert should_escalate(0.60, "confidence_below_threshold", confidence_threshold=0.60) is False
        assert should_escalate(0.75, "confidence_below_threshold", confidence_threshold=0.60) is False

    def test_escalation_record_has_required_fields(self):
        """EscalationRepository.create produces a record with all contract-required fields."""
        from src.tools.escalation_manager import trigger_escalation
        from src.memory.repositories.escalation import EscalationRepository

        mock_repo = MagicMock(spec=EscalationRepository)
        mock_repo.create.return_value = ESCALATION_RECORD

        with patch("src.reports.escalation_formatter._load_schema") as mock_schema, \
             patch("src.reports.escalation_formatter.jsonschema.validate"):
            mock_schema.return_value = {}

            result = trigger_escalation(
                assignment_id=ASSIGNMENT_ID,
                company_name="Acme Healthcare Ltd",
                stage="research",
                reason_code="conflicting_evidence",
                evidence_summary="Website: 50 employees. LinkedIn: 204 employees.",
                required_action="provide_information",
                reason_description="Headcount conflict across sources.",
                confidence_score=0.35,
                escalation_repo=mock_repo,
            )

        record = result["escalation_record"]
        for field in ["id", "assignment_id", "company_name", "stage_at_escalation",
                      "reason_code", "evidence_summary", "required_action"]:
            assert record.get(field), f"Missing required field: {field}"
