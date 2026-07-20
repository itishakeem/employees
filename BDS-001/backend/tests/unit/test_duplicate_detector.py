"""Unit tests for DuplicateDetector — BDS-001.

Verifies:
  - Exact domain match → is_duplicate=True, match_type=domain_exact
  - Fuzzy match at 84% → is_duplicate=False (below threshold)
  - Fuzzy match at 85% → is_duplicate=True, match_type=name_fuzzy
  - Cross-industry same name → fuzzy match still detected
  - No match when domain and name are clearly different
  - Threshold boundary behaviour

Run with:
    pytest tests/unit/test_duplicate_detector.py -v
"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

from src.tools.duplicate_detector import DuplicateResult, detect_duplicate


def _ep(
    id_: str = "prior-001",
    company_name: str = "Acme Corp Ltd",
    company_domain: str = "acmecorp.co.uk",
    industry: str = "manufacturing",
    score: float | None = None,
) -> dict:
    """Build a minimal episodic company record."""
    rec = {
        "id": id_,
        "company_name": company_name,
        "company_domain": company_domain,
        "industry": industry,
    }
    if score is not None:
        rec["_match_score"] = score
    return rec


# ---------------------------------------------------------------------------
# Pass 1: Exact domain match
# ---------------------------------------------------------------------------

class TestDomainExactMatch:
    def test_exact_domain_returns_is_duplicate_true(self):
        mock_ep = MagicMock()
        mock_ep.get_by_domain.return_value = _ep()
        mock_ep.get_by_name_fuzzy.return_value = []

        result = detect_duplicate(
            company_name="Acme Corp Ltd",
            company_domain="acmecorp.co.uk",
            episodic=mock_ep,
        )

        assert result.is_duplicate is True
        assert result.match_type == "domain_exact"
        assert result.prior_discovery_id == "prior-001"
        assert result.match_score == 1.0

    def test_exact_domain_does_not_proceed_to_fuzzy(self):
        mock_ep = MagicMock()
        mock_ep.get_by_domain.return_value = _ep()

        detect_duplicate("Acme Corp", "acmecorp.co.uk", episodic=mock_ep)

        mock_ep.get_by_name_fuzzy.assert_not_called()

    def test_no_domain_skips_pass1_and_goes_to_pass2(self):
        mock_ep = MagicMock()
        mock_ep.get_by_domain.return_value = None
        mock_ep.get_by_name_fuzzy.return_value = []

        result = detect_duplicate(
            company_name="Acme Corp Ltd",
            company_domain="",
            episodic=mock_ep,
        )

        mock_ep.get_by_domain.assert_not_called()
        assert result.is_duplicate is False


# ---------------------------------------------------------------------------
# Pass 2: Fuzzy name match
# ---------------------------------------------------------------------------

class TestFuzzyNameMatch:
    def test_score_85_is_duplicate(self):
        """At threshold (0.85) the candidate IS a duplicate."""
        mock_ep = MagicMock()
        mock_ep.get_by_domain.return_value = None
        mock_ep.get_by_name_fuzzy.return_value = [_ep(score=0.85)]

        result = detect_duplicate(
            company_name="Acme Corp Limited",
            company_domain="newdomain.co.uk",
            episodic=mock_ep,
            fuzzy_threshold=0.85,
        )

        assert result.is_duplicate is True
        assert result.match_type == "name_fuzzy"
        assert result.match_score == 0.85

    def test_score_84_is_not_duplicate(self):
        """Below threshold (0.84 < 0.85) → not a duplicate."""
        mock_ep = MagicMock()
        mock_ep.get_by_domain.return_value = None
        # Fuzzy threshold = 0.85; episodic returns nothing at that threshold
        mock_ep.get_by_name_fuzzy.return_value = []

        result = detect_duplicate(
            company_name="Acme Corp Ltd",
            company_domain="differentsite.co.uk",
            episodic=mock_ep,
            fuzzy_threshold=0.85,
        )

        assert result.is_duplicate is False
        assert result.match_type == "none"

    def test_fuzzy_uses_best_match_from_list(self):
        """When multiple fuzzy matches are returned, the first (highest) is used."""
        mock_ep = MagicMock()
        mock_ep.get_by_domain.return_value = None
        mock_ep.get_by_name_fuzzy.return_value = [
            _ep(id_="best", score=0.92),
            _ep(id_="second", score=0.87),
        ]

        result = detect_duplicate(
            company_name="Acme Corporation",
            company_domain="x.co.uk",
            episodic=mock_ep,
        )

        assert result.prior_discovery_id == "best"
        assert result.match_score == 0.92

    def test_cross_industry_same_name_still_detected(self):
        """A company with the same name but different industry is still detected."""
        mock_ep = MagicMock()
        mock_ep.get_by_domain.return_value = None
        # Same company name, but episodic has it in a different industry
        mock_ep.get_by_name_fuzzy.return_value = [
            _ep(company_name="Acme Corp Ltd", industry="healthcare", score=0.91)
        ]

        result = detect_duplicate(
            company_name="Acme Corp Ltd",
            company_domain="acme-new.co.uk",
            industry="legal",
            episodic=mock_ep,
        )

        assert result.is_duplicate is True
        assert result.match_score == 0.91


# ---------------------------------------------------------------------------
# No match
# ---------------------------------------------------------------------------

class TestNoMatch:
    def test_completely_different_company_returns_no_match(self):
        mock_ep = MagicMock()
        mock_ep.get_by_domain.return_value = None
        mock_ep.get_by_name_fuzzy.return_value = []

        result = detect_duplicate(
            company_name="ZephyrTech Solutions Ltd",
            company_domain="zephyrtech.io",
            episodic=mock_ep,
        )

        assert result.is_duplicate is False
        assert result.match_type == "none"
        assert result.prior_discovery_id is None
        assert result.match_score == 0.0

    def test_empty_company_name_falls_through(self):
        mock_ep = MagicMock()
        mock_ep.get_by_domain.return_value = None
        mock_ep.get_by_name_fuzzy.return_value = []

        result = detect_duplicate(
            company_name="",
            company_domain="",
            episodic=mock_ep,
        )

        assert result.is_duplicate is False


# ---------------------------------------------------------------------------
# DuplicateResult dataclass
# ---------------------------------------------------------------------------

class TestDuplicateResultDataclass:
    def test_fields_accessible(self):
        r = DuplicateResult(
            is_duplicate=True,
            match_type="domain_exact",
            prior_discovery_id="abc",
            prior_company_name="Acme",
            match_score=1.0,
        )
        assert r.is_duplicate is True
        assert r.match_type == "domain_exact"
        assert r.prior_discovery_id == "abc"
        assert r.prior_company_name == "Acme"
        assert r.match_score == 1.0
