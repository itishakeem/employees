"""Stage 8 — AI Opportunity Analysis + ROI Estimation (merged).

Previously stages 8 + 9 — two separate LLM calls, with stage 9 looping once
per opportunity. Now one LLM call that returns both opportunities AND ROI
estimates in a single response.

Token savings vs original: ~25K tokens and 1–N fewer LLM calls per company
(where N is the number of opportunities found).
"""
from __future__ import annotations

import json

from src.config import Config
from src.memory.repositories.opportunity import OpportunityRepository, TechProductCapabilityError
from src.memory.repositories.roi_estimate import ROIEstimateRepository
from src.memory.working import WorkingMemory
from src.scoring.confidence import compute_confidence
from src.tools.claude_client import ClaudeClient, strip_json_fences
from src.utils.logging import get_logger

log = get_logger(__name__)

_SYSTEM_PROMPT = """You identify AI Digital Employee opportunities from company bottlenecks and estimate ROI.

Return ONLY valid JSON — no markdown, no commentary:
{
  "opportunities": [
    {
      "bottleneck_index": 0,
      "digital_employee_name": "Business Discovery Specialist",
      "recommended_capability": "Automated lead qualification and research",
      "value_dimensions": ["time savings", "accuracy improvement"],
      "expected_business_outcome": "Reduce research time by 70% per prospect",
      "priority": "high|medium|low",
      "confidence_score": 0.0,
      "roi": {
        "time_saved_description": "Save X hours per week on Y task",
        "cost_reduction_description": null,
        "efficiency_gain_description": null,
        "revenue_opportunity_description": null,
        "assumptions": ["assumption 1", "assumption 2"]
      }
    }
  ],
  "not_applicable_rationale": null
}

Rules:
- bottleneck_index refers to the position of the bottleneck in the input array (0-based).
- recommended_capability must describe a business outcome, NOT a technology name.
  Good: "Automated invoice processing". Bad: "GPT-4 integration".
- digital_employee_name should match the TechNova Digital Employee most suited.
- At least one roi field (time_saved, cost_reduction, efficiency_gain, revenue_opportunity) must be populated.
- assumptions must have at least 1 item.
- If no genuine opportunities exist, return empty opportunities array and set not_applicable_rationale.
- confidence_score is 0-1.
"""


def analyse_opportunities_and_roi(
    assignment_id: str,
    qualified_company: dict,
    bottleneck_ids: list[str],
    business_profile: dict,
    config: Config,
    working_memory: WorkingMemory,
    opportunity_repo: OpportunityRepository | None = None,
    roi_repo: ROIEstimateRepository | None = None,
    claude: ClaudeClient | None = None,
) -> dict:
    """Stage 8 entry point — opportunities AND ROI in one LLM call.

    Returns:
        {
            "assignment_id": str,
            "opportunity_ids": [str],
            "roi_estimate_ids": [str],
            "not_applicable": bool,
            "not_applicable_rationale": str | None,
            "stage": "opportunities",
        }
    """
    opportunity_repo = opportunity_repo or OpportunityRepository()
    roi_repo = roi_repo or ROIEstimateRepository()
    claude = claude or ClaudeClient(config)

    company_name = qualified_company["company_name"]
    company_id = qualified_company["id"]

    log.info("Stage 8: entry", extra={
        "assignment_id": assignment_id, "stage": "opportunities", "company": company_name,
    })

    # Fetch bottleneck records from working memory (already loaded by stage 6)
    from src.memory.repositories.bottleneck import BottleneckRepository
    bn_repo = BottleneckRepository()
    bottlenecks: list[dict] = []
    for bid in bottleneck_ids:
        try:
            bottlenecks.append(bn_repo.get_by_id(bid))
        except ValueError:
            pass

    if not bottlenecks:
        working_memory.write("opportunity_ids", [])
        working_memory.write("roi_estimate_ids", [])
        working_memory.write("not_applicable_rationale", "No bottlenecks to evaluate")
        working_memory.write("current_stage", "opportunities")
        return {
            "assignment_id": assignment_id,
            "opportunity_ids": [], "roi_estimate_ids": [],
            "not_applicable": True,
            "not_applicable_rationale": "No bottlenecks to evaluate",
            "stage": "opportunities",
        }

    # Normalise JSONB evidence fields
    def _parse_jsonb(v) -> list:
        if isinstance(v, list):
            return v
        if isinstance(v, str):
            try:
                return json.loads(v)
            except Exception:
                return []
        return []

    user_message = json.dumps(
        {
            "company": {
                "company_name": company_name,
                "industry": qualified_company.get("industry", ""),
                "company_size_estimate": business_profile.get("company_size_estimate", ""),
            },
            "bottlenecks": [
                {
                    "index": i,
                    "description": bn.get("description", ""),
                    "bottleneck_category": bn.get("bottleneck_category", "other"),
                    "business_impact": bn.get("business_impact", ""),
                    "severity": bn.get("severity", "medium"),
                }
                for i, bn in enumerate(bottlenecks)
            ],
        },
        indent=2,
        default=str,
    )

    try:
        data = claude.complete_json(
            user_message=user_message,
            system_prompt_text=_SYSTEM_PROMPT,
        )
        if not isinstance(data, dict):
            data = {"opportunities": [], "not_applicable_rationale": "Unexpected response shape"}
    except (ValueError, json.JSONDecodeError):
        log.warning(
            "Stage 8: opportunities response unparseable after retries",
            extra={"assignment_id": assignment_id, "company": company_name},
        )
        data = {"opportunities": [], "not_applicable_rationale": "Response parse failed"}

    not_applicable_rationale = data.get("not_applicable_rationale")
    not_applicable = bool(not_applicable_rationale and not data.get("opportunities"))

    opportunity_ids: list[str] = []
    roi_estimate_ids: list[str] = []

    for opp in data.get("opportunities", []):
        bn_idx = opp.get("bottleneck_index", 0)
        if not isinstance(bn_idx, int) or bn_idx >= len(bottlenecks):
            bn_idx = 0
        linked_bn = bottlenecks[bn_idx]
        evidence = _parse_jsonb(linked_bn.get("evidence", []))
        bn_id = str(linked_bn["id"])

        confidence = float(opp.get("confidence_score") or compute_confidence(evidence))

        # --- Opportunity ---
        try:
            opp_record = opportunity_repo.create(
                qualified_company_id=company_id,
                assignment_id=assignment_id,
                bottleneck_id=bn_id,
                digital_employee_name=opp.get("digital_employee_name", ""),
                recommended_capability=opp.get("recommended_capability", ""),
                value_dimensions=opp.get("value_dimensions", []),
                expected_business_outcome=opp.get("expected_business_outcome", ""),
                priority=opp.get("priority", "medium"),
                confidence_score=confidence,
            )
            opp_id = str(opp_record["id"])
            opportunity_ids.append(opp_id)
        except TechProductCapabilityError as e:
            log.info("Opportunity rejected", extra={"assignment_id": assignment_id, "reason": str(e)})
            continue

        # --- ROI Estimate (embedded in same response) ---
        roi_data = opp.get("roi", {})
        assumptions = roi_data.get("assumptions") or ["Based on industry benchmarks"]
        descriptions = [
            roi_data.get("time_saved_description"),
            roi_data.get("cost_reduction_description"),
            roi_data.get("efficiency_gain_description"),
            roi_data.get("revenue_opportunity_description"),
        ]
        if not any(d for d in descriptions):
            descriptions[0] = "Estimated time savings from automation of manual process"

        try:
            roi_record = roi_repo.create(
                qualified_company_id=company_id,
                assignment_id=assignment_id,
                opportunity_id=opp_id,
                assumptions=assumptions,
                confidence_score=confidence,
                time_saved_description=roi_data.get("time_saved_description"),
                cost_reduction_description=roi_data.get("cost_reduction_description"),
                efficiency_gain_description=roi_data.get("efficiency_gain_description"),
                revenue_opportunity_description=roi_data.get("revenue_opportunity_description"),
            )
            roi_estimate_ids.append(str(roi_record["id"]))
        except ValueError as e:
            log.info("ROI skipped", extra={"assignment_id": assignment_id, "reason": str(e)})

    working_memory.write("opportunity_ids", opportunity_ids)
    working_memory.write("roi_estimate_ids", roi_estimate_ids)
    working_memory.write("not_applicable_rationale", not_applicable_rationale)
    working_memory.write("current_stage", "opportunities")

    log.info("Stage 8 complete", extra={
        "assignment_id": assignment_id, "company": company_name,
        "opportunity_count": len(opportunity_ids), "roi_count": len(roi_estimate_ids),
    })

    return {
        "assignment_id": assignment_id,
        "opportunity_ids": opportunity_ids,
        "roi_estimate_ids": roi_estimate_ids,
        "not_applicable": not_applicable,
        "not_applicable_rationale": not_applicable_rationale,
        "stage": "opportunities",
    }
