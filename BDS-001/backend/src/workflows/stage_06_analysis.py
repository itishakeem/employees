"""Stage 6 — Operational Analysis + Bottleneck Identification (merged).

Previously stages 6 + 7 — two separate LLM calls reading the same data.
Now one LLM call that returns both the workflow analysis and the bottleneck list.

Token savings vs original: ~30K tokens and 1 fewer LLM call per company.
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

_SYSTEM_PROMPT = """You analyse a company's operations from its business profile to identify manual workflows and operational bottlenecks.

Return ONLY valid JSON — no markdown, no commentary:
{
  "workflow_analysis": {
    "workflow_summary": "2-3 sentence overview of how the company operates",
    "manual_workflows": ["description of manual workflow 1"],
    "repetitive_processes": ["repetitive task 1"],
    "customer_journey_summary": "brief description of customer journey",
    "communication_methods": ["email", "phone"],
    "administrative_processes": ["invoicing", "scheduling"]
  },
  "bottlenecks": [
    {
      "description": "specific bottleneck description",
      "bottleneck_category": "manual_data_entry|repetitive_admin|communication_delay|slow_approval|data_duplication|customer_response|sales_inefficiency|other",
      "business_impact": "what this costs the business in time or money",
      "severity": "high|medium|low",
      "confidence_score": 0.0
    }
  ]
}

Rules:
- Base everything strictly on the business profile provided — no assumptions.
- confidence_score is 0-1.
- Identify 2-4 realistic bottlenecks, not hypothetical ones.
- If no clear bottlenecks exist, return empty array for bottlenecks.
"""


def analyse_and_identify_bottlenecks(
    assignment_id: str,
    qualified_company: dict,
    business_profile: dict,
    config: Config,
    working_memory: WorkingMemory,
    bottleneck_repo: BottleneckRepository | None = None,
    claude: ClaudeClient | None = None,
) -> dict:
    """Stage 6 entry point — workflow analysis AND bottleneck identification in one call.

    Returns:
        {
            "assignment_id": str,
            "workflow_analysis": dict,
            "bottleneck_ids": [str],
            "bottleneck_count": int,
            "stage": "analysis",
        }
    """
    bottleneck_repo = bottleneck_repo or BottleneckRepository()
    claude = claude or ClaudeClient(config)

    company_name = qualified_company["company_name"]
    company_id = qualified_company["id"]

    # Normalise profile_sources from JSONB (may arrive as str or list)
    profile_sources = business_profile.get("sources", [])
    if isinstance(profile_sources, str):
        try:
            profile_sources = json.loads(profile_sources)
        except Exception:
            profile_sources = []

    log.info("Stage 6: entry", extra={
        "assignment_id": assignment_id, "stage": "analysis", "company": company_name,
    })

    user_message = json.dumps(
        {
            "company": {
                "company_name": company_name,
                "industry": qualified_company.get("industry", ""),
            },
            "business_profile": {
                "products_services": business_profile.get("products_services", []),
                "revenue_model": business_profile.get("revenue_model", ""),
                "customer_segments": business_profile.get("customer_segments", []),
                "company_size_estimate": business_profile.get("company_size_estimate", ""),
                "growth_stage": business_profile.get("growth_stage", ""),
            },
        },
        indent=2,
        default=str,
    )

    raw_response = claude.complete(
        user_message=user_message,
        system_prompt_text=_SYSTEM_PROMPT,
    )

    try:
        data = json.loads(strip_json_fences(raw_response))
    except json.JSONDecodeError:
        data = {}

    workflow_analysis = data.get("workflow_analysis", {
        "workflow_summary": "",
        "manual_workflows": [],
        "repetitive_processes": [],
        "customer_journey_summary": "",
        "communication_methods": [],
        "administrative_processes": [],
    })
    bottlenecks_raw = data.get("bottlenecks", [])

    # --- Persist Bottlenecks ---
    bottleneck_ids: list[str] = []
    for bn in bottlenecks_raw:
        evidence = profile_sources[:1] if profile_sources else []
        if not evidence:
            continue  # repo requires at least 1 evidence source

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
            bottleneck_ids.append(str(record["id"]))
        except ValueError as e:
            log.info("Bottleneck skipped", extra={"assignment_id": assignment_id, "reason": str(e)})

    working_memory.write("workflow_analysis", workflow_analysis)
    working_memory.write("bottleneck_ids", bottleneck_ids)
    working_memory.write("bottleneck_count", len(bottleneck_ids))
    working_memory.write("current_stage", "analysis")

    log.info("Stage 6 complete", extra={
        "assignment_id": assignment_id, "company": company_name,
        "bottleneck_count": len(bottleneck_ids),
    })

    return {
        "assignment_id": assignment_id,
        "workflow_analysis": workflow_analysis,
        "bottleneck_ids": bottleneck_ids,
        "bottleneck_count": len(bottleneck_ids),
        "stage": "analysis",
    }
