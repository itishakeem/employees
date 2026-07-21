"""Stage 5 — Decision Maker Identification.

Runs domain-scoped Tavily searches (LinkedIn, company website team pages,
Companies House), calls Claude with stage-05-decision-makers.md, persists
DecisionMakerProfile[], and triggers escalation if no decision makers found.

Security constraint: ONLY publicly available information is stored.
Private emails, phone numbers from data brokers, and paid-data sources
are refused at both the prompt and repository layers.
"""
from __future__ import annotations

import json

from src.config import Config
from src.memory.repositories.decision_maker import DecisionMakerRepository, PrivateContactInfoError
from src.memory.working import WorkingMemory
from src.tools.claude_client import ClaudeClient, strip_json_fences
from src.tools.source_validator import build_citation
from src.tools.web_search import TavilyClient
from src.utils.logging import get_logger

log = get_logger(__name__)

_PROMPT_FILE = "stage-05-decision-makers.md"

_DM_SEARCH_QUERIES = [
    "founder CEO owner LinkedIn",
    "managing director director team",
    "about team leadership",
]
_RESULTS_PER_QUERY = 5


def identify_decision_makers(
    assignment_id: str,
    qualified_company: dict,
    config: Config,
    working_memory: WorkingMemory,
    dm_repo: DecisionMakerRepository | None = None,
    claude: ClaudeClient | None = None,
    tavily: TavilyClient | None = None,
    escalation_callback=None,
) -> dict:
    """Stage 5 entry point — identify and persist decision makers for a company.

    Args:
        escalation_callback: Optional callable(assignment_id, stage, reason) to trigger
            escalation when no decision makers found. When None, escalation is logged only.

    Returns:
        {
            "assignment_id": str,
            "decision_maker_count": int,
            "decision_maker_ids": [str],
            "escalated": bool,
            "stage": "decision_makers",
        }
    """
    dm_repo = dm_repo or DecisionMakerRepository()
    claude = claude or ClaudeClient(config)
    tavily = tavily or TavilyClient(config)

    log.info("Stage 5: entry", extra={"assignment_id": assignment_id, "stage": "decision_makers", "company": qualified_company["company_name"]})

    company_name = qualified_company["company_name"]
    company_domain = qualified_company.get("company_domain", "")
    company_id = qualified_company["id"]

    # --- Domain-scoped searches ---
    all_results: list[dict] = []
    seen_urls: set[str] = set()

    for suffix in _DM_SEARCH_QUERIES:
        query = f"{company_name} {suffix}"
        results = tavily.search(query, max_results=_RESULTS_PER_QUERY)
        for r in results:
            url = r.get("url", "")
            if url and url not in seen_urls:
                seen_urls.add(url)
                all_results.append(r)

    # LinkedIn-specific search for decision makers at the company
    linkedin_query = f'site:linkedin.com/in "{company_name}" founder OR CEO OR director OR owner'
    linkedin_results = tavily.search(linkedin_query, max_results=5)
    for r in linkedin_results:
        url = r.get("url", "")
        if url and url not in seen_urls:
            seen_urls.add(url)
            all_results.append(r)

    log.info(
        "DM search complete",
        extra={"assignment_id": assignment_id, "company": company_name, "result_count": len(all_results)},
    )

    # --- Call Claude ---
    user_message = json.dumps(
        {
            "company": {
                "company_name": company_name,
                "company_domain": company_domain,
                "industry": qualified_company.get("industry", ""),
            },
            "search_results": [
                {
                    "url": r.get("url", ""),
                    "title": r.get("title", ""),
                    "content": r.get("content", "")[:800],
                }
                for r in all_results[:30]
            ],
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
            "decision_makers": [],
            "escalation_required": True,
            "escalation_reason": "Decision maker response parse failed",
        }

    decision_makers_raw = response_data.get("decision_makers", [])
    escalation_required = response_data.get("escalation_required", False)
    escalation_reason = response_data.get("escalation_reason")

    # --- Handle escalation ---
    if escalation_required or not decision_makers_raw:
        reason = escalation_reason or "No decision makers found from public sources"
        log.info(
            "Stage 5 escalation triggered",
            extra={"assignment_id": assignment_id, "company": company_name, "reason": reason},
        )
        if escalation_callback:
            escalation_callback(
                assignment_id=assignment_id,
                stage="decision_makers",
                reason_code="no_decision_maker_found",
                evidence_summary=reason,
            )
        return {
            "assignment_id": assignment_id,
            "decision_maker_count": 0,
            "decision_maker_ids": [],
            "escalated": True,
            "stage": "decision_makers",
        }

    # --- Persist DecisionMakerProfiles ---
    try:
        created = dm_repo.create_batch(
            qualified_company_id=company_id,
            assignment_id=assignment_id,
            decision_makers=decision_makers_raw,
        )
    except PrivateContactInfoError as e:
        log.info(
            "Private contact info blocked",
            extra={"assignment_id": assignment_id, "company": company_name, "error": str(e)},
        )
        # Strip contact info and retry
        sanitised = [{**dm, "public_contact_info": None} for dm in decision_makers_raw]
        created = dm_repo.create_batch(
            qualified_company_id=company_id,
            assignment_id=assignment_id,
            decision_makers=sanitised,
        )

    dm_ids = [dm["id"] for dm in created]

    # Update working memory
    working_memory.write("decision_maker_ids", dm_ids)
    working_memory.write("decision_maker_count", len(created))
    working_memory.write("current_stage", "decision_makers")

    log.info(
        "Stage 5 complete",
        extra={
            "assignment_id": assignment_id,
            "company": company_name,
            "dm_count": len(created),
        },
    )

    return {
        "assignment_id": assignment_id,
        "decision_maker_count": len(created),
        "decision_maker_ids": dm_ids,
        "escalated": False,
        "stage": "decision_makers",
    }
