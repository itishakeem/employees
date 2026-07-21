"""Stage 1 — Receive Research Assignment.

Entry point for a new discovery session:
  1. Validate the assignment input against assignment-input.json schema
  2. Load the active ICP definition for context
  3. Call Claude to produce a structured Research Plan
  4. Persist the ResearchAssignment record (stage=planning)
  5. Store the Research Plan in working memory for downstream stages
"""
from __future__ import annotations

import json

from src.config import Config
from src.memory.db import get_connection
from src.memory.repositories.assignment import AssignmentRepository
from src.memory.repositories.icp import ICPRepository
from src.memory.working import WorkingMemory
from src.schemas.validator import validate_against_contract
from src.tools.claude_client import ClaudeClient
from src.utils.logging import get_logger

log = get_logger(__name__)

_PROMPT_FILE = "stage-01-receive.md"


def receive_assignment(
    assignment_input: dict,
    config: Config,
    working_memory: WorkingMemory,
    assignment_repo: AssignmentRepository | None = None,
    icp_repo: ICPRepository | None = None,
    claude: ClaudeClient | None = None,
) -> dict:
    """Process a new research assignment through Stage 1.

    Args:
        assignment_input: Raw JSON from the Sales Manager (n8n webhook body).
        config: Application config.
        working_memory: Current session working memory.
        assignment_repo: Injected for testing; created from config otherwise.
        icp_repo: Injected for testing.
        claude: Injected for testing.

    Returns:
        dict with keys: assignment_id, stage, research_plan
    """
    # --- Step 1: Schema validation ---
    validate_against_contract(assignment_input, "assignment_input")
    log.info(
        "Assignment input validated",
        extra={"stage": "receive", "assignment_id": "(pre-create)"},
    )

    # --- Step 2: Initialise dependencies ---
    assignment_repo = assignment_repo or AssignmentRepository()
    icp_repo = icp_repo or ICPRepository()
    claude = claude or ClaudeClient(config)

    log.info(
        "Stage 1: entry",
        extra={
            "stage": "receive",
            "company": assignment_input.get("company_name", ""),
            "target_industry": assignment_input.get("target_industry", ""),
        },
    )

    # --- Step 3: Load ICP definition ---
    icp = icp_repo.get_active(assignment_input["icp_id"])

    # --- Step 4: Build Claude prompt context ---
    prompt_context = {
        "target_industry": assignment_input["target_industry"],
        "geographic_region": assignment_input["geographic_region"],
        "research_objective": assignment_input["research_objective"],
        "company_size_range": {
            "min": assignment_input.get("company_size_min"),
            "max": assignment_input.get("company_size_max"),
        },
        "icp_criteria": {
            "target_industries": icp.get("target_industries", []),
            "target_regions": icp.get("target_regions", []),
            "size_range_min": icp.get("size_range_min"),
            "size_range_max": icp.get("size_range_max"),
            "business_model_types": icp.get("business_model_types", []),
            "exclusion_rules": icp.get("exclusion_rules", []),
            "custom_rules": icp.get("custom_rules", []),
        },
        "historical_context": assignment_input.get("historical_context", ""),
    }

    user_message = (
        "You have received a new research assignment. "
        "Here are the assignment details:\n\n"
        + json.dumps(prompt_context, indent=2, default=str)
        + "\n\nProduce the Research Plan as instructed."
    )

    # --- Step 5: Build deterministic Research Plan (no LLM call — saves ~4K tokens) ---
    target = assignment_input["target_industry"]
    region = assignment_input["geographic_region"]
    size_min = assignment_input.get("company_size_min", 10)
    size_max = assignment_input.get("company_size_max", 500)
    objective = assignment_input.get("research_objective", "")

    research_plan = {
        "assignment_understanding": (
            f"Discover {target} companies in {region} with {size_min}–{size_max} employees. "
            f"Objective: {objective}"
        ),
        "key_research_questions": [
            f"Which {target} SMBs in {region} have {size_min}–{size_max} employees?",
            "What manual or repetitive workflows exist in their operations, sales, or admin?",
            "Who are the key decision makers (founder, CEO, director)?",
            "Where can a Digital Employee create measurable value?",
        ],
        "discovery_strategy": f"{target} companies {region} SME B2B",
        "qualification_focus": "ICP match on size, industry, region, and B2B business model",
        "success_definition": f"3–5 qualified {target} companies with identified AI opportunities",
        "risk_flags": [],
        "estimated_complexity": "medium",
    }

    # --- Step 6: Persist the ResearchAssignment ---
    assignment = assignment_repo.create(
        icp_id=assignment_input["icp_id"],
        target_industry=assignment_input["target_industry"],
        geographic_region=assignment_input["geographic_region"],
        research_objective=assignment_input["research_objective"],
        sales_manager_id=assignment_input["sales_manager_id"],
        company_size_min=assignment_input.get("company_size_min"),
        company_size_max=assignment_input.get("company_size_max"),
    )
    assignment_id = str(assignment["id"])

    # Advance to planning stage
    assignment_repo.update_stage(assignment_id, "planning")

    # Persist research_plan to DB so the orchestrator can resume after a restart
    with get_connection() as _conn:
        with _conn.cursor() as _cur:
            _cur.execute(
                "UPDATE research_assignments SET research_plan = %s::jsonb WHERE id = %s;",
                (json.dumps(research_plan), assignment_id),
            )

    # --- Step 7: Store context in working memory for downstream stages ---
    working_memory.write("assignment_id", assignment_id)
    working_memory.write("assignment_input", assignment_input)
    working_memory.write("icp", icp)
    working_memory.write("research_plan", research_plan)
    working_memory.write("current_stage", "planning")

    log.info(
        "Stage 1 complete — Research Plan generated",
        extra={"stage": "receive", "assignment_id": assignment_id},
    )

    return {
        "assignment_id": assignment_id,
        "stage": "planning",
        "research_plan": research_plan,
    }
