"""Stage 6 — Operational Analysis.

Calls Claude with stage-06-analysis.md + BusinessProfile context to map
the company's workflows, customer journey, and manual processes.
Persists the analysis to working memory for Stage 7.
"""
from __future__ import annotations

import json

from src.config import Config
from src.memory.working import WorkingMemory
from src.tools.claude_client import ClaudeClient
from src.utils.logging import get_logger

log = get_logger(__name__)

_PROMPT_FILE = "stage-06-analysis.md"


def analyse_operations(
    assignment_id: str,
    qualified_company: dict,
    business_profile: dict,
    config: Config,
    working_memory: WorkingMemory,
    claude: ClaudeClient | None = None,
) -> dict:
    """Stage 6 entry point — produce a Business Workflow Analysis.

    Returns:
        {
            "assignment_id": str,
            "workflow_analysis": dict,
            "stage": "analysis",
        }
    """
    claude = claude or ClaudeClient(config)

    log.info(
        "Stage 6: entry",
        extra={"assignment_id": assignment_id, "stage": "analysis", "company": qualified_company["company_name"]},
    )

    user_message = json.dumps(
        {
            "company": {
                "company_name": qualified_company["company_name"],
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
    )

    raw_response = claude.complete(
        user_message=user_message,
        system_prompt_path=_PROMPT_FILE,
    )

    try:
        workflow_analysis = json.loads(raw_response)
    except json.JSONDecodeError:
        workflow_analysis = {
            "workflow_summary": "",
            "customer_journey_summary": "",
            "communication_methods": [],
            "administrative_processes": [],
            "manual_workflows": [],
            "repetitive_processes": [],
            "confidence_score": 0.0,
            "analysis_notes": "Response parse failed",
        }

    # Persist to working memory for Stage 7 + Stage 10 report builder
    working_memory.write("workflow_analysis", workflow_analysis)
    working_memory.write("current_stage", "analysis")

    log.info(
        "Stage 6 complete",
        extra={
            "assignment_id": assignment_id,
            "company": qualified_company["company_name"],
            "manual_workflow_count": len(workflow_analysis.get("manual_workflows", [])),
            "confidence_score": workflow_analysis.get("confidence_score"),
        },
    )

    return {
        "assignment_id": assignment_id,
        "workflow_analysis": workflow_analysis,
        "stage": "analysis",
    }
