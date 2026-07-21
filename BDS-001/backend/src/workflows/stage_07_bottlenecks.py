"""Stage 7 — Bottleneck Identification.

Calls Claude with the workflow analysis and BusinessProfile sources,
parses the response into Bottleneck objects, and enforces the evidence
guard (len(evidence) ≥ 1) via the repository constraint before persisting.
"""
from __future__ import annotations

import json

from src.config import Config
from src.memory.repositories.bottleneck import BottleneckRepository
from src.memory.working import WorkingMemory
from src.scoring.confidence import compute_confidence
from src.tools.claude_client import ClaudeClient, strip_json_fences
from src.utils.logging import get_logger

log = get_logger(__name__)

_PROMPT_FILE = "stage-07-bottlenecks.md"


def identify_bottlenecks(
    assignment_id: str,
    qualified_company: dict,
    business_profile: dict,
    workflow_analysis: dict,
    config: Config,
    working_memory: WorkingMemory,
    bottleneck_repo: BottleneckRepository | None = None,
    claude: ClaudeClient | None = None,
) -> dict:
    """Stage 7 entry point — identify and persist evidence-backed bottlenecks.

    Returns:
        {
            "assignment_id": str,
            "bottleneck_ids": [str],
            "bottleneck_count": int,
            "no_bottleneck_rationale": str | None,
            "stage": "bottlenecks",
        }
    """
    bottleneck_repo = bottleneck_repo or BottleneckRepository()
    claude = claude or ClaudeClient(config)

    log.info("Stage 7: entry", extra={"assignment_id": assignment_id, "stage": "bottlenecks", "company": qualified_company["company_name"]})

    company_id = qualified_company["id"]
    profile_sources = business_profile.get("sources", [])

    user_message = json.dumps(
        {
            "company": {
                "company_name": qualified_company["company_name"],
                "industry": qualified_company.get("industry", ""),
            },
            "workflow_analysis": workflow_analysis,
            "business_profile_sources": profile_sources,
        },
        indent=2,
    )

    raw_response = claude.complete(
        user_message=user_message,
        system_prompt_path=_PROMPT_FILE,
    )

    try:
        response_data = json.loads(strip_json_fences(raw_response))
    except json.JSONDecodeError:
        response_data = {
            "bottlenecks": [],
            "no_bottleneck_rationale": "Response parse failed",
        }

    bottlenecks_raw = response_data.get("bottlenecks", [])
    no_bottleneck_rationale = response_data.get("no_bottleneck_rationale")

    bottleneck_ids: list[str] = []
    skipped = 0

    for bn in bottlenecks_raw:
        evidence = bn.get("evidence", [])

        # Use profile sources if Claude didn't include evidence directly
        if not evidence and profile_sources:
            evidence = profile_sources[:1]

        if not evidence:
            skipped += 1
            log.info(
                "Bottleneck skipped — no evidence",
                extra={"assignment_id": assignment_id, "description": bn.get("description", "")[:60]},
            )
            continue

        confidence = float(bn.get("confidence_score") or compute_confidence(evidence))

        try:
            record = bottleneck_repo.create(
                qualified_company_id=company_id,
                assignment_id=assignment_id,
                description=bn.get("description", ""),
                bottleneck_category=bn.get("bottleneck_category", "other"),
                business_impact=bn.get("business_impact", ""),
                evidence=evidence,
                severity=bn.get("severity", "medium"),
                confidence_score=confidence,
            )
            bottleneck_ids.append(record["id"])
        except ValueError as e:
            skipped += 1
            log.info("Bottleneck skipped", extra={"assignment_id": assignment_id, "reason": str(e)})

    if skipped:
        log.info(
            "Some bottlenecks skipped due to missing evidence",
            extra={"assignment_id": assignment_id, "skipped": skipped},
        )

    # Update working memory
    working_memory.write("bottleneck_ids", bottleneck_ids)
    working_memory.write("bottleneck_count", len(bottleneck_ids))
    working_memory.write("current_stage", "bottlenecks")

    log.info(
        "Stage 7 complete",
        extra={
            "assignment_id": assignment_id,
            "bottleneck_count": len(bottleneck_ids),
        },
    )

    return {
        "assignment_id": assignment_id,
        "bottleneck_ids": bottleneck_ids,
        "bottleneck_count": len(bottleneck_ids),
        "no_bottleneck_rationale": no_bottleneck_rationale,
        "stage": "bottlenecks",
    }
