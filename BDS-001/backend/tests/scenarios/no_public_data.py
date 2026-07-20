"""No-public-data escalation scenario test for BDS-001.

Verifies that when Stage 2 (company discovery) or Stage 4 (business research)
finds no publicly accessible information for a company, BDS-001:
  - fires an escalation with reason_code=no_public_information_available
  - marks the assignment as needs_validation rather than complete
  - does NOT fabricate or invent information to fill gaps

Run with:
    pytest tests/scenarios/no_public_data.py -v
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
ESCALATION_ID = str(uuid.uuid4())

# A company with literally no web presence
QUALIFIED_COMPANY = {
    "id": COMPANY_ID,
    "company_name": "Ghostly Ventures Ltd",
    "company_domain": "ghostlyventures.co.uk",
    "industry": "consulting",
}

# Tavily returns no results for this domain
EMPTY_SEARCH_RESULTS: list[dict] = []

# Claude can't find anything either
CLAUDE_NO_DATA_RESPONSE = {
    "company_description": None,
    "products_services": [],
    "revenue_model": None,
    "customer_segments": [],
    "company_size_estimate": None,
    "growth_stage": None,
    "confidence_score": 0.0,
    "source_inconsistency": False,
    "inconsistency_details": None,
    "information_age_flag": False,
    "sources": [],
}

ESCALATION_RECORD = {
    "id": ESCALATION_ID,
    "assignment_id": ASSIGNMENT_ID,
    "company_name": "Ghostly Ventures Ltd",
    "stage_at_escalation": "research",
    "reason_code": "no_public_information_available",
    "reason_description": "No public web presence found for ghostlyventures.co.uk",
    "evidence_summary": "Tavily search returned 0 results. Company website is unreachable.",
    "required_action": "provide_information",
    "confidence_score": 0.0,
    "resolved": False,
    "notified_at": datetime.now(timezone.utc).isoformat(),
    "created_at": datetime.now(timezone.utc).isoformat(),
}


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestNoPublicDataEscalation:

    @patch("src.workflows.stage_04_research.EscalationManager")
    @patch("src.workflows.stage_04_research.BusinessProfileRepository")
    @patch("src.workflows.stage_04_research.TavilySearchClient")
    @patch("src.workflows.stage_04_research.ClaudeClient")
    def test_escalation_fires_with_no_public_data_code(
        self, mock_claude_cls, mock_tavily_cls, mock_bp_cls, mock_esm_cls
    ):
        """Stage 4 fires reason_code=no_public_information_available when no sources found."""
        from src.workflows.stage_04_research import research_business_profile
        from src.config import Config

        mock_claude = MagicMock()
        mock_claude.complete.return_value = json.dumps(CLAUDE_NO_DATA_RESPONSE)
        mock_claude_cls.return_value = mock_claude

        mock_tavily = MagicMock()
        mock_tavily.search.return_value = EMPTY_SEARCH_RESULTS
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
        codes = [c.get("reason_code") for c in escalation_calls]
        assert "no_public_information_available" in codes, \
            f"Expected no_public_information_available, got: {codes}"

    @patch("src.workflows.stage_04_research.EscalationManager")
    @patch("src.workflows.stage_04_research.BusinessProfileRepository")
    @patch("src.workflows.stage_04_research.TavilySearchClient")
    @patch("src.workflows.stage_04_research.ClaudeClient")
    def test_assignment_marked_needs_validation_not_complete(
        self, mock_claude_cls, mock_tavily_cls, mock_bp_cls, mock_esm_cls
    ):
        """Working memory records needs_validation when no public data is found."""
        from src.workflows.stage_04_research import research_business_profile
        from src.config import Config

        mock_claude = MagicMock()
        mock_claude.complete.return_value = json.dumps(CLAUDE_NO_DATA_RESPONSE)
        mock_claude_cls.return_value = mock_claude

        mock_tavily = MagicMock()
        mock_tavily.search.return_value = EMPTY_SEARCH_RESULTS
        mock_tavily_cls.return_value = mock_tavily

        mock_bp_repo = MagicMock()
        mock_bp_cls.return_value = mock_bp_repo

        mock_esm = MagicMock()
        mock_esm.trigger_escalation.return_value = {
            "escalation_record": ESCALATION_RECORD,
            "notification_payload": {},
        }
        mock_esm_cls.return_value = mock_esm

        wm = WorkingMemory()
        config = MagicMock(spec=Config)
        config.confidence_threshold = 0.60

        research_business_profile(
            assignment_id=ASSIGNMENT_ID,
            qualified_company=QUALIFIED_COMPANY,
            config=config,
            working_memory=wm,
            business_profile_repo=mock_bp_repo,
            escalation_manager=mock_esm,
            claude=mock_claude,
            tavily=mock_tavily,
        )

        # Stage must not mark itself as complete — discovery needs human input
        completion_status = wm.read("completion_status")
        assert completion_status != "complete", \
            "completion_status must NOT be 'complete' when no public data is available"

    @patch("src.workflows.stage_04_research.EscalationManager")
    @patch("src.workflows.stage_04_research.BusinessProfileRepository")
    @patch("src.workflows.stage_04_research.TavilySearchClient")
    @patch("src.workflows.stage_04_research.ClaudeClient")
    def test_no_business_profile_created_when_sources_empty(
        self, mock_claude_cls, mock_tavily_cls, mock_bp_cls, mock_esm_cls
    ):
        """BusinessProfileRepository.create must NOT be called when sources list is empty."""
        from src.workflows.stage_04_research import research_business_profile
        from src.config import Config

        mock_claude = MagicMock()
        mock_claude.complete.return_value = json.dumps(CLAUDE_NO_DATA_RESPONSE)
        mock_claude_cls.return_value = mock_claude

        mock_tavily = MagicMock()
        mock_tavily.search.return_value = EMPTY_SEARCH_RESULTS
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

        # BusinessProfileRepository.create raises ValueError on empty sources — must not be called
        mock_bp_repo.create.assert_not_called()

    def test_should_escalate_always_true_for_no_public_data(self):
        """should_escalate always returns True for no_public_information_available."""
        from src.tools.escalation_manager import should_escalate

        assert should_escalate(0.0, "no_public_information_available") is True
        # Even if somehow confidence is above threshold, this reason always escalates
        assert should_escalate(0.95, "no_public_information_available") is True
