"""Stage 9 — ROI Estimation.

For each DigitalEmployeeOpportunity, calls Claude with stage-09-roi.md
to estimate business value across four dimensions. Enforces the repository
constraint (≥1 assumption, ≥1 populated description field).
"""
from __future__ import annotations

import json

from src.config import Config
from src.memory.repositories.bottleneck import BottleneckRepository
from src.memory.repositories.opportunity import OpportunityRepository
from src.memory.repositories.roi_estimate import ROIEstimateRepository
from src.memory.working import WorkingMemory
from src.scoring.confidence import compute_confidence
from src.tools.claude_client import ClaudeClient, strip_json_fences
from src.utils.logging import get_logger

log = get_logger(__name__)

_PROMPT_FILE = "stage-09-roi.md"


def estimate_roi(
    assignment_id: str,
    qualified_company: dict,
    opportunity_ids: list[str],
    config: Config,
    working_memory: WorkingMemory,
    roi_repo: ROIEstimateRepository | None = None,
    opportunity_repo: OpportunityRepository | None = None,
    bottleneck_repo: BottleneckRepository | None = None,
    claude: ClaudeClient | None = None,
) -> dict:
    """Stage 9 entry point — estimate ROI for each opportunity.

    Returns:
        {
            "assignment_id": str,
            "roi_estimate_ids": [str],
            "roi_count": int,
            "stage": "roi",
        }
    """
    roi_repo = roi_repo or ROIEstimateRepository()
    opportunity_repo = opportunity_repo or OpportunityRepository()
    bottleneck_repo = bottleneck_repo or BottleneckRepository()
    claude = claude or ClaudeClient(config)

    log.info("Stage 9: entry", extra={"assignment_id": assignment_id, "stage": "roi", "company": qualified_company["company_name"]})

    company_id = qualified_company["id"]
    roi_estimate_ids: list[str] = []

    for opp_id in opportunity_ids:
        try:
            opp = opportunity_repo.get_by_id(opp_id)
        except ValueError:
            log.info("Opportunity not found", extra={"assignment_id": assignment_id, "opp_id": opp_id})
            continue

        # Fetch linked bottleneck for evidence (used for confidence scoring)
        linked_bottleneck: dict = {}
        if opp.get("bottleneck_id"):
            try:
                linked_bottleneck = bottleneck_repo.get_by_id(opp["bottleneck_id"])
            except ValueError:
                pass

        evidence = _parse_jsonb(linked_bottleneck.get("evidence", []))

        user_message = json.dumps(
            {
                "company": {
                    "company_name": qualified_company["company_name"],
                    "industry": qualified_company.get("industry", ""),
                    "company_size_estimate": qualified_company.get("company_size_estimate", ""),
                },
                "opportunity": {
                    "digital_employee_name": opp.get("digital_employee_name", ""),
                    "recommended_capability": opp.get("recommended_capability", ""),
                    "value_dimensions": _parse_jsonb(opp.get("value_dimensions", [])),
                    "expected_business_outcome": opp.get("expected_business_outcome", ""),
                },
                "linked_bottleneck": {
                    "description": linked_bottleneck.get("description", ""),
                    "business_impact": linked_bottleneck.get("business_impact", ""),
                    "severity": linked_bottleneck.get("severity", "medium"),
                },
            },
            indent=2,
        )

        raw_response = claude.complete(
            user_message=user_message,
            system_prompt_path=_PROMPT_FILE,
        )

        try:
            roi_data = json.loads(strip_json_fences(raw_response))
        except json.JSONDecodeError:
            roi_data = {
                "time_saved_description": None,
                "cost_reduction_description": "Unable to estimate — parse failed",
                "efficiency_gain_description": None,
                "revenue_opportunity_description": None,
                "assumptions": ["Estimate based on industry standard benchmarks"],
                "confidence_score": 0.2,
                "estimation_notes": "Response parse failed",
            }

        confidence = float(
            roi_data.get("confidence_score")
            or compute_confidence(evidence)
        )

        try:
            roi_record = roi_repo.create(
                qualified_company_id=company_id,
                assignment_id=assignment_id,
                opportunity_id=opp_id,
                assumptions=roi_data.get("assumptions", ["No assumptions documented"]),
                confidence_score=confidence,
                time_saved_description=roi_data.get("time_saved_description"),
                cost_reduction_description=roi_data.get("cost_reduction_description"),
                efficiency_gain_description=roi_data.get("efficiency_gain_description"),
                revenue_opportunity_description=roi_data.get("revenue_opportunity_description"),
            )
            roi_estimate_ids.append(roi_record["id"])
        except ValueError as e:
            log.info(
                "ROI estimate skipped",
                extra={"assignment_id": assignment_id, "opp_id": opp_id, "reason": str(e)},
            )

    # Update working memory
    working_memory.write("roi_estimate_ids", roi_estimate_ids)
    working_memory.write("current_stage", "roi")

    log.info(
        "Stage 9 complete",
        extra={"assignment_id": assignment_id, "roi_count": len(roi_estimate_ids)},
    )

    return {
        "assignment_id": assignment_id,
        "roi_estimate_ids": roi_estimate_ids,
        "roi_count": len(roi_estimate_ids),
        "stage": "roi",
    }


def _parse_jsonb(value) -> list:
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            import json as _json
            return _json.loads(value)
        except Exception:
            return []
    return []
