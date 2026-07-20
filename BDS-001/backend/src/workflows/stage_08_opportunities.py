"""Stage 8 — AI Opportunity Analysis.

For each bottleneck, calls the DE Library matcher to find relevant Digital
Employees, then calls Claude with stage-08-opportunities.md to evaluate
which bottlenecks warrant a DigitalEmployeeOpportunity recommendation.

Enforces the value gate: if Claude finds no measurable value, sets
not_applicable flag rather than forcing a recommendation.
"""
from __future__ import annotations

import json

from src.config import Config
from src.memory.longterm import LongTermMemory
from src.memory.repositories.opportunity import OpportunityRepository, TechProductCapabilityError
from src.memory.working import WorkingMemory
from src.scoring.confidence import compute_confidence
from src.tools.claude_client import ClaudeClient
from src.utils.logging import get_logger

log = get_logger(__name__)

_PROMPT_FILE = "stage-08-opportunities.md"


def analyse_opportunities(
    assignment_id: str,
    qualified_company: dict,
    bottlenecks: list[dict],
    config: Config,
    working_memory: WorkingMemory,
    opportunity_repo: OpportunityRepository | None = None,
    longterm: LongTermMemory | None = None,
    claude: ClaudeClient | None = None,
) -> dict:
    """Stage 8 entry point — evaluate bottlenecks for DE opportunity.

    Returns:
        {
            "assignment_id": str,
            "opportunity_ids": [str],
            "opportunity_count": int,
            "not_applicable": bool,
            "not_applicable_rationale": str | None,
            "stage": "opportunities",
        }
    """
    opportunity_repo = opportunity_repo or OpportunityRepository()
    longterm = longterm or LongTermMemory()
    claude = claude or ClaudeClient(config)

    log.info("Stage 8: entry", extra={"assignment_id": assignment_id, "stage": "opportunities", "company": qualified_company["company_name"]})

    company_id = qualified_company["id"]
    industry = qualified_company.get("industry", "")

    # Fetch DE Library suggestions for each bottleneck category
    de_library: list[dict] = []
    seen_de_names: set[str] = set()
    for bn in bottlenecks:
        category = bn.get("bottleneck_category", "other")
        des = longterm.get_digital_employee_by_capability(category, industry)
        for de in des:
            name = de.get("name", "")
            if name and name not in seen_de_names:
                seen_de_names.add(name)
                de_library.append(de)

    user_message = json.dumps(
        {
            "company": {
                "company_name": qualified_company["company_name"],
                "industry": industry,
            },
            "bottlenecks": [
                {
                    "id": bn.get("id", ""),
                    "description": bn.get("description", ""),
                    "bottleneck_category": bn.get("bottleneck_category", ""),
                    "business_impact": bn.get("business_impact", ""),
                    "severity": bn.get("severity", "medium"),
                }
                for bn in bottlenecks
            ],
            "digital_employee_library": de_library[:10],
        },
        indent=2,
    )

    raw_response = claude.complete(
        user_message=user_message,
        system_prompt_path=_PROMPT_FILE,
    )

    try:
        response_data = json.loads(raw_response)
    except json.JSONDecodeError:
        response_data = {
            "opportunities": [],
            "not_applicable": True,
            "not_applicable_rationale": "Response parse failed",
        }

    not_applicable = response_data.get("not_applicable", False)
    not_applicable_rationale = response_data.get("not_applicable_rationale")

    opportunity_ids: list[str] = []

    if not not_applicable:
        for opp in response_data.get("opportunities", []):
            # Find the bottleneck record for confidence scoring
            bn_id = opp.get("bottleneck_id", "")
            linked_bn = next((b for b in bottlenecks if str(b.get("id")) == bn_id), None)
            evidence = linked_bn.get("evidence", []) if linked_bn else []
            confidence = float(opp.get("confidence_score") or compute_confidence(evidence))

            try:
                record = opportunity_repo.create(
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
                opportunity_ids.append(record["id"])
            except TechProductCapabilityError as e:
                log.info(
                    "Opportunity rejected — tech product capability name",
                    extra={"assignment_id": assignment_id, "reason": str(e)},
                )

    # Update working memory
    working_memory.write("opportunity_ids", opportunity_ids)
    working_memory.write("opportunity_count", len(opportunity_ids))
    working_memory.write("not_applicable", not_applicable)
    working_memory.write("not_applicable_rationale", not_applicable_rationale)
    working_memory.write("current_stage", "opportunities")

    log.info(
        "Stage 8 complete",
        extra={
            "assignment_id": assignment_id,
            "opportunity_count": len(opportunity_ids),
            "not_applicable": not_applicable,
        },
    )

    return {
        "assignment_id": assignment_id,
        "opportunity_ids": opportunity_ids,
        "opportunity_count": len(opportunity_ids),
        "not_applicable": not_applicable,
        "not_applicable_rationale": not_applicable_rationale,
        "stage": "opportunities",
    }
