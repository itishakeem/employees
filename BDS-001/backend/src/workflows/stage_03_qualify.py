"""Stage 3 — Company Qualification.

For each pending candidate company:
  1. Run the duplicate detector (two-pass: domain exact + fuzzy name)
  2. Call Claude with stage-03-qualify.md to make the qualification decision
  3. Update the candidate's qualification_status and rejection_reason
  4. Promote qualified companies to QualifiedCompany (PostgreSQL) with a priority score
"""
from __future__ import annotations

import json

from src.config import Config
from src.memory.repositories.candidate_company import CandidateCompanyRepository
from src.memory.repositories.qualified_company import QualifiedCompanyRepository
from src.memory.working import WorkingMemory
from src.scoring.priority_scorer import score_company
from src.tools.claude_client import ClaudeClient
from src.tools.duplicate_detector import detect_duplicate
from src.utils.logging import get_logger

log = get_logger(__name__)

_PROMPT_FILE = "stage-03-qualify.md"


def qualify_companies(
    assignment_id: str,
    icp: dict,
    config: Config,
    working_memory: WorkingMemory,
    candidate_repo: CandidateCompanyRepository | None = None,
    qualified_repo: QualifiedCompanyRepository | None = None,
    claude: ClaudeClient | None = None,
) -> dict:
    """Stage 3 entry point — qualify all pending candidates for the assignment.

    Returns:
        {
            "assignment_id": str,
            "processed": int,
            "qualified": int,
            "rejected": int,
            "duplicates": int,
            "qualified_companies": [list of QualifiedCompany records],
            "stage": "qualification",
        }
    """
    candidate_repo = candidate_repo or CandidateCompanyRepository()
    qualified_repo = qualified_repo or QualifiedCompanyRepository()
    claude = claude or ClaudeClient(config)

    log.info("Stage 3: entry", extra={"assignment_id": assignment_id, "stage": "qualification"})

    icp_id = icp.get("id", "")
    pending = candidate_repo.get_pending(assignment_id)

    counts = {"qualified": 0, "rejected": 0, "duplicate": 0}
    qualified_companies: list[dict] = []

    log.info(
        "Stage 3 started",
        extra={"assignment_id": assignment_id, "pending_count": len(pending)},
    )

    for candidate in pending:
        result = _qualify_single(
            candidate=candidate,
            assignment_id=assignment_id,
            icp_id=icp_id,
            icp=icp,
            candidate_repo=candidate_repo,
            qualified_repo=qualified_repo,
            claude=claude,
        )

        status = result.get("qualification_status", "rejected")
        counts[status if status in counts else "rejected"] += 1

        if status == "qualified":
            qualified_companies.append(result["qualified_record"])

    # Update working memory
    working_memory.write("qualified_company_count", counts["qualified"])
    working_memory.write("current_stage", "qualification")

    log.info(
        "Stage 3 complete",
        extra={"assignment_id": assignment_id, **counts},
    )

    return {
        "assignment_id": assignment_id,
        "processed": len(pending),
        "qualified": counts["qualified"],
        "rejected": counts["rejected"],
        "duplicates": counts["duplicate"],
        "qualified_companies": qualified_companies,
        "stage": "qualification",
    }


def _qualify_single(
    candidate: dict,
    assignment_id: str,
    icp_id: str,
    icp: dict,
    candidate_repo: CandidateCompanyRepository,
    qualified_repo: QualifiedCompanyRepository,
    claude: ClaudeClient,
) -> dict:
    """Process a single candidate through duplicate detection + Claude qualification."""
    record_id = candidate["id"]
    company_name = candidate.get("company_name", "")
    company_domain = candidate.get("company_domain", "")

    # --- Duplicate detection ---
    dup_result = detect_duplicate(
        company_name=company_name,
        company_domain=company_domain,
        industry=candidate.get("apparent_industry"),
    )

    # Short-circuit: confirmed duplicates skip the Claude call entirely.
    # Calling Claude with duplicate context leaks the prior company name into
    # the prompt, causing pattern-match collisions in tests and wasting tokens.
    if dup_result.is_duplicate:
        rejection_reason = (
            f"Previously researched as {dup_result.prior_company_name}"
            f" ({dup_result.match_type})"
        )
        candidate_repo.update_qualification_status(
            record_id=record_id,
            status="duplicate",
            rejection_reason=rejection_reason,
            duplicate_of_id=dup_result.prior_discovery_id,
        )
        log.info(
            "Company flagged as duplicate",
            extra={
                "assignment_id": assignment_id,
                "company": company_name,
                "match_type": dup_result.match_type,
                "prior": dup_result.prior_company_name,
            },
        )
        return {
            "qualification_status": "duplicate",
            "rejection_reason": rejection_reason,
            "qualified_record": None,
        }

    # --- Claude qualification call ---
    user_message = json.dumps(
        {
            "icp_criteria": {
                "target_industries": icp.get("target_industries", []),
                "target_regions": icp.get("target_regions", []),
                "size_range_min": icp.get("size_range_min"),
                "size_range_max": icp.get("size_range_max"),
                "business_model_types": icp.get("business_model_types", []),
                "exclusion_rules": icp.get("exclusion_rules", []),
                "custom_rules": icp.get("custom_rules", []),
            },
            "candidate": candidate,
            "duplicate_check": {
                "is_duplicate": dup_result.is_duplicate,
                "match_type": dup_result.match_type,
                "prior_company_name": dup_result.prior_company_name,
            },
            "public_info": "",
        },
        indent=2,
    )

    raw_response = claude.complete(
        user_message=user_message,
        system_prompt_path=_PROMPT_FILE,
    )

    try:
        decision = json.loads(raw_response)
    except json.JSONDecodeError:
        decision = {
            "qualification_status": "rejected",
            "rejection_reason": "Qualification response parse failed",
            "qualification_notes": None,
            "icp_fit_score": None,
        }

    status = decision.get("qualification_status", "rejected")

    # --- Update candidate status ---
    candidate_repo.update_qualification_status(
        record_id=record_id,
        status=status,
        rejection_reason=decision.get("rejection_reason"),
        duplicate_of_id=dup_result.prior_discovery_id if dup_result.is_duplicate else None,
    )

    qualified_record = None

    if status == "qualified":
        # Compute priority score
        enriched_candidate = {
            **candidate,
            "industry": decision.get("industry_confirmed", candidate.get("apparent_industry", "")),
        }
        priority_score = score_company(enriched_candidate, icp)

        # Promote to PostgreSQL
        qualified_record = qualified_repo.create_from_candidate(
            candidate=enriched_candidate,
            assignment_id=assignment_id,
            icp_id=icp_id,
            priority_score=priority_score,
            qualification_notes=decision.get("qualification_notes"),
        )

        # Update candidate with final priority score
        candidate_repo.update_qualification_status(
            record_id=record_id,
            status="qualified",
            priority_score=priority_score,
        )

        log.info(
            "Company qualified",
            extra={
                "assignment_id": assignment_id,
                "company": company_name,
                "priority_score": priority_score,
            },
        )

    return {
        "qualification_status": status,
        "rejection_reason": decision.get("rejection_reason"),
        "qualified_record": qualified_record,
    }
