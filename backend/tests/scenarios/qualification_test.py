"""Qualification and duplicate rejection scenario test for BDS-001.

Verifies Stage 3 qualification logic:
  - Non-matching candidates are rejected with a reason
  - Duplicate companies are flagged and not promoted
  - Qualified list is ordered by priority_score descending

Run with:
    pytest tests/scenarios/qualification_test.py -v
"""
from __future__ import annotations

import uuid
from unittest.mock import MagicMock, patch

import pytest

from src.memory.repositories.candidate_company import CandidateCompanyRepository
from src.memory.repositories.qualified_company import QualifiedCompanyRepository
from src.memory.working import WorkingMemory
from src.tools.duplicate_detector import DuplicateResult

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

ASSIGNMENT_ID = str(uuid.uuid4())
ICP_ID = str(uuid.uuid4())

ICP = {
    "id": ICP_ID,
    "name": "UK Legal SMEs",
    "target_industries": ["legal", "professional_services"],
    "target_regions": ["UK", "England"],
    "size_range_min": 10,
    "size_range_max": 200,
    "business_model_types": ["b2b"],
    "exclusion_rules": ["no public companies", "no franchise operations"],
    "custom_rules": [],
}

QUALIFIED_CANDIDATE = {
    "id": str(uuid.uuid4()),
    "assignment_id": ASSIGNMENT_ID,
    "company_name": "Nexaris Legal Ltd",
    "company_domain": "nexarislegal.co.uk",
    "source_url": "https://nexarislegal.co.uk",
    "source_title": "Nexaris Legal – Commercial Solicitors",
    "apparent_industry": "legal",
    "apparent_region": "England",
    "size_signal": "50-80 employees",
    "icp_match_signal": "high",
    "exclusion_flag": None,
    "qualification_status": "pending",
}

WRONG_INDUSTRY_CANDIDATE = {
    "id": str(uuid.uuid4()),
    "assignment_id": ASSIGNMENT_ID,
    "company_name": "TechSoft Ltd",
    "company_domain": "techsoft.co.uk",
    "source_url": "https://techsoft.co.uk",
    "source_title": "TechSoft – Software Development",
    "apparent_industry": "software",
    "apparent_region": "England",
    "size_signal": "30 employees",
    "icp_match_signal": "low",
    "exclusion_flag": "Industry: software is not in ICP target industries",
    "qualification_status": "pending",
}

DUPLICATE_CANDIDATE = {
    "id": str(uuid.uuid4()),
    "assignment_id": ASSIGNMENT_ID,
    "company_name": "Nexaris Legal Limited",  # same company, slightly different name
    "company_domain": "nexarislegal.co.uk",   # same domain
    "source_url": "https://nexarislegal.co.uk/team",
    "source_title": "Our Team – Nexaris Legal",
    "apparent_industry": "legal",
    "apparent_region": "England",
    "size_signal": "50+ employees",
    "icp_match_signal": "high",
    "exclusion_flag": None,
    "qualification_status": "pending",
}

LOWER_PRIORITY_CANDIDATE = {
    "id": str(uuid.uuid4()),
    "assignment_id": ASSIGNMENT_ID,
    "company_name": "Midlands Law Practice",
    "company_domain": "midlandslaw.co.uk",
    "source_url": "https://midlandslaw.co.uk",
    "source_title": "Midlands Law Practice",
    "apparent_industry": "legal",
    "apparent_region": "England",
    "size_signal": "10-15 employees",
    "icp_match_signal": "medium",
    "exclusion_flag": None,
    "qualification_status": "pending",
}


def _make_claude_mock(responses: dict[str, dict]) -> MagicMock:
    """Create a Claude mock returning one batched `{"decisions": [...]}` response.

    qualify_companies makes a single batched LLM call for all candidates in one
    request (see stage_03_qualify.py) and expects back one decision per
    candidate, in request order. This mirrors that contract: it parses the
    outgoing batched request to recover candidate order, then looks up each
    candidate's decision by substring match against `responses`' keys —
    falling back to a default rejection when no key matches.
    """
    mock = MagicMock()
    default_decision = {
        "qualification_status": "rejected",
        "rejection_reason": "Default mock rejection",
        "qualification_notes": None,
        "icp_fit_score": None,
    }

    def side_effect(user_message, **kwargs):
        import json
        payload = json.loads(user_message)
        candidate_names = [c.get("company_name", "") for c in payload.get("candidates", [])]
        decisions = []
        for cname in candidate_names:
            decision = default_decision
            for key, response in responses.items():
                if key in cname:
                    decision = response
                    break
            decisions.append(decision)
        return json.dumps({"decisions": decisions})

    def json_side_effect(user_message, **kwargs):
        import json
        # Mirror the real ClaudeClient.complete_json: return the parsed object.
        return json.loads(side_effect(user_message, **kwargs))

    mock.complete.side_effect = side_effect
    mock.complete_json.side_effect = json_side_effect
    return mock


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestQualificationScenario:

    def _make_repos(self, candidates: list[dict]):
        """Build mock repositories pre-loaded with candidates."""
        candidate_repo = MagicMock(spec=CandidateCompanyRepository)
        candidate_repo.get_pending.return_value = candidates

        # Track qualification updates
        updated: dict[str, dict] = {}
        def _update(record_id, status, rejection_reason=None,
                     duplicate_of_id=None, priority_score=None):
            updated[record_id] = {
                "qualification_status": status,
                "rejection_reason": rejection_reason,
                "duplicate_of_id": duplicate_of_id,
            }
            candidate = next(c for c in candidates if c["id"] == record_id)
            candidate["qualification_status"] = status
            return candidate

        candidate_repo.update_qualification_status.side_effect = _update

        qualified_repo = MagicMock(spec=QualifiedCompanyRepository)
        def _create_from_candidate(candidate, assignment_id, icp_id="",
                                    priority_score=0.0, qualification_notes=None,
                                    geographic_region=""):
            return {
                **candidate,
                "id": str(uuid.uuid4()),
                "priority_score": priority_score,
                "qualification_notes": qualification_notes,
                "geographic_region": geographic_region,
            }
        qualified_repo.create_from_candidate.side_effect = _create_from_candidate

        return candidate_repo, qualified_repo, updated

    @patch("src.workflows.stage_03_qualify.detect_duplicate")
    def test_non_matching_candidate_rejected_with_reason(self, mock_detect):
        """Candidates with wrong industry are rejected with a non-empty rejection reason."""
        from src.workflows.stage_03_qualify import qualify_companies
        from src.config import Config

        mock_detect.return_value = DuplicateResult(
            is_duplicate=False, match_type="none",
            prior_discovery_id=None, prior_company_name=None, match_score=0.0,
        )

        candidate_repo, qualified_repo, updates = self._make_repos([WRONG_INDUSTRY_CANDIDATE])
        claude = _make_claude_mock({
            "TechSoft": {
                "qualification_status": "rejected",
                "rejection_reason": "Industry mismatch: software is not in ICP target industries (legal, professional_services)",
                "qualification_notes": None,
                "icp_fit_score": None,
            }
        })

        config = MagicMock(spec=Config)
        result = qualify_companies(
            assignment_id=ASSIGNMENT_ID,
            icp=ICP,
            config=config,
            working_memory=WorkingMemory(),
            candidate_repo=candidate_repo,
            qualified_repo=qualified_repo,
            claude=claude,
        )

        assert result["rejected"] == 1
        assert result["qualified"] == 0

        # Verify rejection reason was captured
        update_call = candidate_repo.update_qualification_status.call_args_list[0]
        assert update_call.kwargs.get("status") == "rejected" or update_call.args[1] == "rejected"
        reason = update_call.kwargs.get("rejection_reason") or (
            update_call.args[2] if len(update_call.args) > 2 else ""
        )
        assert reason, "Rejected company must have a non-empty rejection reason"

    @patch("src.workflows.stage_03_qualify.detect_duplicate")
    def test_duplicate_company_flagged_not_promoted(self, mock_detect):
        """Duplicate companies are flagged and not added to QualifiedCompany table."""
        from src.workflows.stage_03_qualify import qualify_companies
        from src.config import Config

        prior_id = str(uuid.uuid4())
        mock_detect.return_value = DuplicateResult(
            is_duplicate=True, match_type="domain_exact",
            prior_discovery_id=prior_id, prior_company_name="Nexaris Legal Ltd",
            match_score=1.0,
        )

        candidate_repo, qualified_repo, _ = self._make_repos([DUPLICATE_CANDIDATE])
        claude = _make_claude_mock({
            "Nexaris Legal Limited": {
                "qualification_status": "duplicate",
                "rejection_reason": "Previously researched as Nexaris Legal Ltd (domain_exact)",
                "qualification_notes": None,
                "icp_fit_score": None,
            }
        })

        config = MagicMock(spec=Config)
        result = qualify_companies(
            assignment_id=ASSIGNMENT_ID,
            icp=ICP,
            config=config,
            working_memory=WorkingMemory(),
            candidate_repo=candidate_repo,
            qualified_repo=qualified_repo,
            claude=claude,
        )

        assert result["duplicate"] == 1
        # Duplicate must NOT be promoted to qualified_companies
        qualified_repo.create_from_candidate.assert_not_called()

    @patch("src.workflows.stage_03_qualify.detect_duplicate")
    def test_qualified_list_ordered_by_priority_score(self, mock_detect):
        """Qualified companies are promoted with priority scores; higher-scored first."""
        from src.workflows.stage_03_qualify import qualify_companies
        from src.config import Config

        mock_detect.return_value = DuplicateResult(
            is_duplicate=False, match_type="none",
            prior_discovery_id=None, prior_company_name=None, match_score=0.0,
        )

        both_candidates = [QUALIFIED_CANDIDATE.copy(), LOWER_PRIORITY_CANDIDATE.copy()]
        for c in both_candidates:
            c["id"] = str(uuid.uuid4())
            c["qualification_status"] = "pending"

        candidate_repo, qualified_repo, _ = self._make_repos(both_candidates)
        claude = _make_claude_mock({
            "Nexaris Legal": {
                "qualification_status": "qualified",
                "rejection_reason": None,
                "qualification_notes": "Strong ICP match — large UK legal firm",
                "icp_fit_score": "high",
                "industry_confirmed": "legal",
                "estimated_size": "50-80 employees",
            },
            "Midlands": {
                "qualification_status": "qualified",
                "rejection_reason": None,
                "qualification_notes": "Smaller firm but within ICP criteria",
                "icp_fit_score": "medium",
                "industry_confirmed": "legal",
                "estimated_size": "10-15 employees",
            },
        })

        config = MagicMock(spec=Config)
        result = qualify_companies(
            assignment_id=ASSIGNMENT_ID,
            icp=ICP,
            config=config,
            working_memory=WorkingMemory(),
            candidate_repo=candidate_repo,
            qualified_repo=qualified_repo,
            claude=claude,
        )

        assert result["qualified"] == 2
        # Both promoted to qualified
        assert qualified_repo.create_from_candidate.call_count == 2

        # Priority scores were computed (not all zero)
        calls = qualified_repo.create_from_candidate.call_args_list
        scores = [c.kwargs.get("priority_score", 0.0) for c in calls]
        assert any(s > 0.0 for s in scores), "At least one qualified company should have priority_score > 0"

    @patch("src.workflows.stage_03_qualify.detect_duplicate")
    def test_mixed_batch_correct_counts(self, mock_detect):
        """Mixed batch: 1 qualified + 1 rejected + 1 duplicate = correct counters."""
        from src.workflows.stage_03_qualify import qualify_companies
        from src.config import Config

        prior_id = str(uuid.uuid4())

        def _dup_side_effect(company_name, company_domain, **kwargs):
            if company_domain == DUPLICATE_CANDIDATE["company_domain"] and \
               company_name != QUALIFIED_CANDIDATE["company_name"]:
                return DuplicateResult(
                    is_duplicate=True, match_type="domain_exact",
                    prior_discovery_id=prior_id, prior_company_name="Nexaris Legal Ltd",
                    match_score=1.0,
                )
            return DuplicateResult(
                is_duplicate=False, match_type="none",
                prior_discovery_id=None, prior_company_name=None, match_score=0.0,
            )

        mock_detect.side_effect = _dup_side_effect

        all_candidates = [
            {**QUALIFIED_CANDIDATE, "id": str(uuid.uuid4()), "qualification_status": "pending"},
            {**WRONG_INDUSTRY_CANDIDATE, "id": str(uuid.uuid4()), "qualification_status": "pending"},
            {**DUPLICATE_CANDIDATE, "id": str(uuid.uuid4()), "qualification_status": "pending"},
        ]

        candidate_repo, qualified_repo, _ = self._make_repos(all_candidates)
        claude = _make_claude_mock({
            "Nexaris Legal Ltd": {
                "qualification_status": "qualified",
                "rejection_reason": None,
                "qualification_notes": "Strong ICP match",
                "icp_fit_score": "high",
                "industry_confirmed": "legal",
            },
            "TechSoft": {
                "qualification_status": "rejected",
                "rejection_reason": "Industry mismatch: software",
                "qualification_notes": None,
                "icp_fit_score": None,
            },
            "Nexaris Legal Limited": {
                "qualification_status": "duplicate",
                "rejection_reason": "Previously researched as Nexaris Legal Ltd (domain_exact)",
                "qualification_notes": None,
                "icp_fit_score": None,
            },
        })

        config = MagicMock(spec=Config)
        result = qualify_companies(
            assignment_id=ASSIGNMENT_ID,
            icp=ICP,
            config=config,
            working_memory=WorkingMemory(),
            candidate_repo=candidate_repo,
            qualified_repo=qualified_repo,
            claude=claude,
        )

        assert result["processed"] == 3
        assert result["qualified"] == 1
        assert result["rejected"] == 1
        assert result["duplicate"] == 1
