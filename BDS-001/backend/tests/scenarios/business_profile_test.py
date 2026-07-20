"""Business profile and decision maker scenario tests for BDS-001.

Verifies Stage 4 + Stage 5 output:
  - BusinessProfile has ≥1 source citation per material claim
  - confidence_score is computed from citations
  - DecisionMakerProfile has a source_url
  - Private contact info is blocked at repository layer

Run with:
    pytest tests/scenarios/business_profile_test.py -v
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from src.memory.repositories.business_profile import BusinessProfileRepository
from src.memory.repositories.decision_maker import (
    DecisionMakerRepository,
    PrivateContactInfoError,
)
from src.memory.working import WorkingMemory
from src.tools.source_validator import (
    any_source_outdated,
    build_citation,
    calculate_recency_months,
    check_source_consistency,
    classify_source_type,
    classify_source_type_for_company,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

ASSIGNMENT_ID = str(uuid.uuid4())
COMPANY_ID = str(uuid.uuid4())

QUALIFIED_COMPANY = {
    "id": COMPANY_ID,
    "company_name": "Nexaris Legal Ltd",
    "company_domain": "nexarislegal.co.uk",
    "industry": "legal",
}

VALID_SOURCES = [
    {
        "url": "https://nexarislegal.co.uk/about",
        "title": "About Nexaris Legal",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "source_type": "official_site",
        "recency_months": 1,
    },
    {
        "url": "https://companieshouse.gov.uk/company/12345678",
        "title": "Nexaris Legal Ltd — Companies House",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "source_type": "directory",
        "recency_months": 3,
    },
]

CLAUDE_PROFILE_RESPONSE = {
    "products_services": ["Commercial contract review", "IP licensing", "Dispute resolution"],
    "revenue_model": "Hourly billing and retainer",
    "customer_segments": ["SME tech companies", "Scale-ups"],
    "company_size_estimate": "50-100 employees",
    "growth_stage": "growth",
    "sources": VALID_SOURCES,
    "confidence_score": 0.82,
    "information_age_flag": False,
    "research_notes": "Strong official site coverage; Companies House data current.",
}

CLAUDE_DM_RESPONSE = {
    "decision_makers": [
        {
            "full_name": "Sarah Okafor",
            "role": "Managing Partner",
            "role_category": "ceo_md",
            "linkedin_url": "https://linkedin.com/in/sarahokafor",
            "public_contact_info": None,
            "source_url": "https://nexarislegal.co.uk/team",
            "confidence_score": 0.88,
            "verification_notes": "Listed as Managing Partner on company team page",
        }
    ],
    "escalation_required": False,
    "escalation_reason": None,
}


# ---------------------------------------------------------------------------
# Source validator unit tests (T057 + T058)
# ---------------------------------------------------------------------------

class TestSourceValidator:

    def test_classify_official_site(self):
        url = "https://nexarislegal.co.uk/about"
        result = classify_source_type_for_company(url, "nexarislegal.co.uk")
        assert result == "official_site"

    def test_classify_news_domain(self):
        result = classify_source_type("https://bbc.co.uk/news/business-12345")
        assert result == "news"

    def test_classify_social_linkedin(self):
        result = classify_source_type("https://linkedin.com/in/johndoe")
        assert result == "social"

    def test_classify_directory(self):
        result = classify_source_type("https://companieshouse.gov.uk/company/123")
        assert result == "directory"

    def test_build_citation_official_site(self):
        citation = build_citation(
            url="https://nexarislegal.co.uk/services",
            title="Our Services",
            retrieved_at=datetime.now(timezone.utc).isoformat(),
            company_domain="nexarislegal.co.uk",
        )
        assert citation["source_type"] == "official_site"
        assert citation["url"] == "https://nexarislegal.co.uk/services"
        assert "recency_months" in citation
        assert citation["recency_months"] >= 0

    def test_build_citation_has_all_required_fields(self):
        citation = build_citation(
            url="https://example.com/news",
            title="Example News",
            retrieved_at="2025-01-15T10:00:00Z",
        )
        required = {"url", "title", "retrieved_at", "source_type", "recency_months"}
        assert required.issubset(set(citation.keys()))

    def test_calculate_recency_months_iso_date_in_content(self):
        # A content string with a date 6 months ago relative to "now" would give ~6
        # We test the function returns a non-negative int
        content = "Published: 2024-01-01"
        months = calculate_recency_months(content=content)
        assert isinstance(months, int)
        assert months >= 0

    def test_any_source_outdated_true(self):
        sources = [
            {"recency_months": 5},
            {"recency_months": 24},  # outdated
        ]
        assert any_source_outdated(sources, threshold_months=18) is True

    def test_any_source_outdated_false(self):
        sources = [
            {"recency_months": 3},
            {"recency_months": 10},
        ]
        assert any_source_outdated(sources, threshold_months=18) is False

    def test_check_source_consistency_age_spread(self):
        sources = [
            {"recency_months": 1},
            {"recency_months": 30},
        ]
        is_consistent, conflicts = check_source_consistency(sources)
        assert is_consistent is False
        assert len(conflicts) > 0


# ---------------------------------------------------------------------------
# BusinessProfile repository unit tests
# ---------------------------------------------------------------------------

class TestBusinessProfileRepository:

    def test_create_requires_at_least_one_source(self):
        repo = BusinessProfileRepository()
        with pytest.raises(ValueError, match="at least one source"):
            repo.create(
                qualified_company_id=COMPANY_ID,
                assignment_id=ASSIGNMENT_ID,
                products_services=["Legal services"],
                revenue_model="Hourly billing",
                customer_segments=["SMEs"],
                company_size_estimate="50-100",
                growth_stage="growth",
                sources=[],  # empty — should raise
                confidence_score=0.8,
            )


# ---------------------------------------------------------------------------
# DecisionMaker repository security tests
# ---------------------------------------------------------------------------

class TestDecisionMakerRepositoryPrivacyGuard:

    def test_private_email_blocked(self):
        repo = DecisionMakerRepository()
        dm_with_email = {
            "full_name": "Sarah Okafor",
            "role": "Managing Partner",
            "role_category": "ceo_md",
            "source_url": "https://nexarislegal.co.uk/team",
            "confidence_score": 0.88,
            "public_contact_info": "sokafor@nexarislegal.co.uk",
        }
        with pytest.raises(PrivateContactInfoError):
            # We can't call the DB in unit tests, so mock get_connection
            with patch("src.memory.repositories.decision_maker.get_connection") as mock_conn:
                mock_ctx = MagicMock()
                mock_conn.return_value.__enter__ = MagicMock(return_value=mock_ctx)
                mock_conn.return_value.__exit__ = MagicMock(return_value=False)
                repo.create_batch(
                    qualified_company_id=COMPANY_ID,
                    assignment_id=ASSIGNMENT_ID,
                    decision_makers=[dm_with_email],
                )

    def test_public_linkedin_url_allowed(self):
        """LinkedIn public profile URLs in public_contact_info are not rejected."""
        from src.memory.repositories.decision_maker import _is_public_contact_info
        assert _is_public_contact_info("https://linkedin.com/in/sarahokafor") is True

    def test_phone_number_blocked(self):
        from src.memory.repositories.decision_maker import _is_public_contact_info
        assert _is_public_contact_info("+447911123456") is False

    def test_apollo_io_reference_blocked(self):
        from src.memory.repositories.decision_maker import _is_public_contact_info
        assert _is_public_contact_info("Found via apollo.io") is False

    def test_none_contact_info_allowed(self):
        from src.memory.repositories.decision_maker import _is_public_contact_info
        assert _is_public_contact_info(None) is True


# ---------------------------------------------------------------------------
# Stage 4 integration scenario test
# ---------------------------------------------------------------------------

class TestStage4ResearchScenario:

    @patch("src.workflows.stage_04_research.BusinessProfileRepository")
    @patch("src.workflows.stage_04_research.TavilyClient")
    @patch("src.workflows.stage_04_research.ClaudeClient")
    def test_business_profile_has_sources_and_confidence_score(
        self, mock_claude_cls, mock_tavily_cls, mock_profile_cls
    ):
        """Stage 4 produces a BusinessProfile with ≥1 source and a confidence_score > 0."""
        import json
        from src.workflows.stage_04_research import research_business_profile
        from src.config import Config

        # Mock Claude response
        mock_claude = MagicMock()
        mock_claude.complete.return_value = json.dumps(CLAUDE_PROFILE_RESPONSE)
        mock_claude_cls.return_value = mock_claude

        # Mock Tavily returning results
        mock_tavily = MagicMock()
        mock_tavily.search.return_value = [
            {
                "url": "https://nexarislegal.co.uk/about",
                "title": "About Nexaris Legal",
                "content": "Nexaris Legal provides commercial contract review services.",
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
            }
        ]
        mock_tavily.fetch_url.return_value = {"url": "", "title": "", "content": ""}
        mock_tavily_cls.return_value = mock_tavily

        # Mock profile repository
        mock_repo = MagicMock()
        mock_repo.create.return_value = {
            "id": str(uuid.uuid4()),
            "confidence_score": 0.82,
            "source_count": 2,
        }
        mock_profile_cls.return_value = mock_repo

        config = MagicMock(spec=Config)
        result = research_business_profile(
            assignment_id=ASSIGNMENT_ID,
            qualified_company=QUALIFIED_COMPANY,
            config=config,
            working_memory=WorkingMemory(),
            profile_repo=mock_repo,
            claude=mock_claude,
            tavily=mock_tavily,
        )

        assert result["confidence_score"] > 0
        assert result["source_count"] >= 1
        assert "business_profile_id" in result

        # Verify repository was called with at least one source
        call_kwargs = mock_repo.create.call_args.kwargs
        assert len(call_kwargs.get("sources", [])) >= 1


# ---------------------------------------------------------------------------
# Stage 5 integration scenario test
# ---------------------------------------------------------------------------

class TestStage5DecisionMakerScenario:

    @patch("src.workflows.stage_05_decision_makers.DecisionMakerRepository")
    @patch("src.workflows.stage_05_decision_makers.TavilyClient")
    @patch("src.workflows.stage_05_decision_makers.ClaudeClient")
    def test_decision_maker_has_source_url(
        self, mock_claude_cls, mock_tavily_cls, mock_dm_cls
    ):
        """Stage 5 persists DecisionMakerProfile with source_url populated."""
        import json
        from src.workflows.stage_05_decision_makers import identify_decision_makers
        from src.config import Config

        mock_claude = MagicMock()
        mock_claude.complete.return_value = json.dumps(CLAUDE_DM_RESPONSE)
        mock_claude_cls.return_value = mock_claude

        mock_tavily = MagicMock()
        mock_tavily.search.return_value = [
            {
                "url": "https://nexarislegal.co.uk/team",
                "title": "Our Team",
                "content": "Sarah Okafor — Managing Partner",
            }
        ]
        mock_tavily_cls.return_value = mock_tavily

        dm_record = {
            "id": str(uuid.uuid4()),
            "full_name": "Sarah Okafor",
            "source_url": "https://nexarislegal.co.uk/team",
            "confidence_score": 0.88,
        }
        mock_dm_repo = MagicMock()
        mock_dm_repo.create_batch.return_value = [dm_record]
        mock_dm_cls.return_value = mock_dm_repo

        config = MagicMock(spec=Config)
        result = identify_decision_makers(
            assignment_id=ASSIGNMENT_ID,
            qualified_company=QUALIFIED_COMPANY,
            config=config,
            working_memory=WorkingMemory(),
            dm_repo=mock_dm_repo,
            claude=mock_claude,
            tavily=mock_tavily,
        )

        assert result["decision_maker_count"] == 1
        assert result["escalated"] is False

        # Verify the decision maker had source_url in the create call
        call_kwargs = mock_dm_repo.create_batch.call_args.kwargs
        dms = call_kwargs.get("decision_makers", [])
        assert len(dms) >= 1
        assert dms[0].get("source_url"), "DecisionMakerProfile must have source_url"

    @patch("src.workflows.stage_05_decision_makers.DecisionMakerRepository")
    @patch("src.workflows.stage_05_decision_makers.TavilyClient")
    @patch("src.workflows.stage_05_decision_makers.ClaudeClient")
    def test_escalation_triggered_when_no_decision_makers(
        self, mock_claude_cls, mock_tavily_cls, mock_dm_cls
    ):
        """Stage 5 triggers escalation callback when Claude finds no decision makers."""
        import json
        from src.workflows.stage_05_decision_makers import identify_decision_makers
        from src.config import Config

        mock_claude = MagicMock()
        mock_claude.complete.return_value = json.dumps({
            "decision_makers": [],
            "escalation_required": True,
            "escalation_reason": "No public leadership information found for this company",
        })
        mock_claude_cls.return_value = mock_claude

        mock_tavily = MagicMock()
        mock_tavily.search.return_value = []
        mock_tavily_cls.return_value = mock_tavily

        escalation_log: list[dict] = []
        def _capture_escalation(**kwargs):
            escalation_log.append(kwargs)

        config = MagicMock(spec=Config)
        result = identify_decision_makers(
            assignment_id=ASSIGNMENT_ID,
            qualified_company=QUALIFIED_COMPANY,
            config=config,
            working_memory=WorkingMemory(),
            dm_repo=MagicMock(),
            claude=mock_claude,
            tavily=mock_tavily,
            escalation_callback=_capture_escalation,
        )

        assert result["escalated"] is True
        assert result["decision_maker_count"] == 0
        assert len(escalation_log) == 1
        assert escalation_log[0]["reason_code"] == "no_decision_maker_found"
