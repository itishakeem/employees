"""Stage 3 — Company Qualification (batched).

Sends ALL pending candidates in a SINGLE LLM call instead of one per candidate.
This reduces ~8–12 LLM calls down to 1, saving the most tokens of any stage.

The duplicate detector still runs per-candidate (in-process, no LLM) before
the batch call, so previously researched companies are filtered out cheaply.
"""
from __future__ import annotations

import json

from src.config import Config
from src.memory.repositories.candidate_company import CandidateCompanyRepository
from src.memory.repositories.qualified_company import QualifiedCompanyRepository
from src.memory.working import WorkingMemory
from src.scoring.priority_scorer import score_company
from src.tools.claude_client import ClaudeClient, strip_json_fences
from src.tools.duplicate_detector import detect_duplicate
from src.utils.logging import get_logger

log = get_logger(__name__)

_SYSTEM_PROMPT = """You qualify candidate companies against an Ideal Customer Profile (ICP).

Return ONLY valid JSON — no markdown fences, no commentary:
{
  "decisions": [
    {
      "company_name": "exact name from input",
      "qualification_status": "qualified|rejected|duplicate",
      "rejection_reason": null,
      "industry_confirmed": "confirmed industry string",
      "icp_fit_score": 0.0
    }
  ]
}

Rules:
- Return exactly one decision per candidate, in the same order as input.
- qualification_status must be one of: qualified, rejected, duplicate.
- icp_fit_score is 0–1 (1 = perfect ICP match).
- rejection_reason is required when status is rejected or duplicate, null otherwise.
- Be strict: reject companies that don't clearly match the ICP size, industry, and region.
- Mark as duplicate if already_researched is true in the input.
"""


def qualify_companies(
    assignment_id: str,
    icp: dict,
    config: Config,
    working_memory: WorkingMemory,
    candidate_repo: CandidateCompanyRepository | None = None,
    qualified_repo: QualifiedCompanyRepository | None = None,
    claude: ClaudeClient | None = None,
) -> dict:
    """Stage 3 — qualify all pending candidates in ONE batched LLM call.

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

    pending = candidate_repo.get_pending(assignment_id)
    if not pending:
        log.info("Stage 3: no pending candidates", extra={"assignment_id": assignment_id})
        return {
            "assignment_id": assignment_id,
            "processed": 0, "qualified": 0, "rejected": 0, "duplicates": 0,
            "qualified_companies": [], "stage": "qualification",
        }

    log.info("Stage 3 started", extra={"assignment_id": assignment_id, "pending_count": len(pending)})

    # --- Pre-filter: duplicate detection (in-process, no LLM) ---
    pre_checked = []
    for candidate in pending:
        dup = detect_duplicate(
            company_name=candidate.get("company_name", ""),
            company_domain=candidate.get("company_domain", ""),
            industry=candidate.get("apparent_industry"),
        )
        pre_checked.append({
            **candidate,
            "already_researched": dup.is_duplicate,
            "duplicate_reason": (
                f"Previously researched as {dup.prior_company_name} ({dup.match_type})"
                if dup.is_duplicate else None
            ),
        })

    # --- Single batched LLM call ---
    user_message = json.dumps(
        {
            "icp_criteria": {
                "target_industries": icp.get("target_industries", []),
                "target_regions": icp.get("target_regions", []),
                "size_range_min": icp.get("size_range_min"),
                "size_range_max": icp.get("size_range_max"),
                "business_model_types": icp.get("business_model_types", []),
                "exclusion_rules": icp.get("exclusion_rules", []),
            },
            "candidates": [
                {
                    "company_name": c.get("company_name", ""),
                    "company_domain": c.get("company_domain", ""),
                    "apparent_industry": c.get("apparent_industry", ""),
                    "apparent_region": c.get("apparent_region", ""),
                    "size_signal": c.get("size_signal", ""),
                    "icp_match_signal": c.get("icp_match_signal", "low"),
                    "exclusion_flag": c.get("exclusion_flag"),
                    "source_title": c.get("source_title", ""),
                    "already_researched": c.get("already_researched", False),
                }
                for c in pre_checked
            ],
        },
        indent=2,
        default=str,
    )

    # Retrying JSON call — the free-tier model intermittently returns unparseable
    # output; without retry a single bad response rejects every candidate and
    # silently skips stages 4–10. complete_json re-prompts before giving up.
    try:
        parsed = claude.complete_json(
            user_message=user_message,
            system_prompt_text=_SYSTEM_PROMPT,
        )
        decisions = parsed.get("decisions", []) if isinstance(parsed, dict) else []
    except (ValueError, json.JSONDecodeError):
        log.warning(
            "Stage 3: qualification response unparseable after retries — rejecting all",
            extra={"assignment_id": assignment_id},
        )
        decisions = []

    # Pad decisions if LLM returned fewer than candidates
    while len(decisions) < len(pre_checked):
        decisions.append({"qualification_status": "rejected", "rejection_reason": "No decision returned"})

    # --- Process decisions ---
    counts = {"qualified": 0, "rejected": 0, "duplicate": 0}
    qualified_companies: list[dict] = []
    geo_region = (icp.get("target_regions") or [""])[0]
    icp_id = str(icp.get("id", ""))

    for candidate, decision in zip(pre_checked, decisions):
        record_id = candidate["id"]
        status = decision.get("qualification_status", "rejected")
        rejection_reason = decision.get("rejection_reason")
        industry_confirmed = decision.get("industry_confirmed", candidate.get("apparent_industry", ""))

        if status not in ("qualified", "rejected", "duplicate"):
            status = "rejected"
            rejection_reason = f"Invalid status from LLM: {status}"

        # Update candidate status
        candidate_repo.update_qualification_status(
            record_id=record_id,
            status=status,
            rejection_reason=rejection_reason,
        )

        counts[status if status in counts else "rejected"] += 1

        if status == "qualified":
            enriched = {**candidate, "industry": industry_confirmed}
            priority_score = score_company(enriched, icp)

            qualified_record = qualified_repo.create_from_candidate(
                candidate=enriched,
                assignment_id=assignment_id,
                icp_id=icp_id,
                priority_score=priority_score,
                geographic_region=geo_region,
            )
            candidate_repo.update_qualification_status(
                record_id=record_id,
                status="qualified",
                priority_score=priority_score,
            )
            qualified_companies.append(qualified_record)

            log.info(
                "Company qualified",
                extra={"assignment_id": assignment_id, "company": candidate.get("company_name"),
                       "priority_score": priority_score},
            )

    working_memory.write("qualified_company_count", counts["qualified"])
    working_memory.write("current_stage", "qualification")

    log.info("Stage 3 complete", extra={"assignment_id": assignment_id, **counts})

    return {
        "assignment_id": assignment_id,
        "processed": len(pre_checked),
        **counts,
        "qualified_companies": qualified_companies,
        "stage": "qualification",
    }
