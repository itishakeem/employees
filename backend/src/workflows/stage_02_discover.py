"""Stage 2 — Company Discovery.

Builds targeted Tavily search queries from the ICP definition and Research Plan,
collects CandidateCompany records, calls Claude to reason over results,
and persists candidates to the n8n session store for Stage 3 qualification.
"""
from __future__ import annotations

import json

from src.config import Config
from src.memory.repositories.candidate_company import CandidateCompanyRepository
from src.memory.working import WorkingMemory
from src.tools.claude_client import ClaudeClient, strip_json_fences
from src.tools.web_search import TavilyClient
from src.utils.logging import get_logger

log = get_logger(__name__)

_PROMPT_FILE = "stage-02-discover.md"
_MAX_QUERIES = 3   # was 5 — fewer targeted queries beat many broad ones
_RESULTS_PER_QUERY = 5   # was 8


def _build_search_queries(icp: dict, research_plan: dict) -> list[str]:
    """Generate targeted Tavily search queries from ICP + Research Plan."""
    queries: list[str] = []

    industries = icp.get("target_industries", [])
    regions = icp.get("target_regions", [])

    # Base queries: industry × region combinations (capped)
    for industry in industries[:3]:
        for region in regions[:2]:
            queries.append(f"{industry} companies {region}")
            queries.append(f"top {industry} businesses {region} SME")

    # Research Plan discovery strategy queries
    strategy = research_plan.get("discovery_strategy", "")
    if strategy:
        queries.append(strategy[:150])  # Tavily query length limit

    # Key questions as queries
    for question in research_plan.get("key_research_questions", [])[:2]:
        queries.append(question[:150])

    return queries[:_MAX_QUERIES]


def discover_companies(
    assignment_id: str,
    icp: dict,
    research_plan: dict,
    config: Config,
    working_memory: WorkingMemory,
    candidate_repo: CandidateCompanyRepository | None = None,
    claude: ClaudeClient | None = None,
    tavily: TavilyClient | None = None,
) -> dict:
    """Stage 2 entry point — discover candidate companies for the assignment.

    Returns:
        {
            "assignment_id": str,
            "candidates_created": int,
            "stage": "discovery",
            "discovery_notes": str,
        }
    """
    candidate_repo = candidate_repo or CandidateCompanyRepository()
    claude = claude or ClaudeClient(config)
    tavily = tavily or TavilyClient(config)

    log.info("Stage 2: entry", extra={"assignment_id": assignment_id, "stage": "discovery"})

    # --- Build search queries ---
    queries = _build_search_queries(icp, research_plan)
    log.info(
        "Running discovery queries",
        extra={"assignment_id": assignment_id, "query_count": len(queries)},
    )

    # --- Execute Tavily searches ---
    all_results: list[dict] = []
    for query in queries:
        results = tavily.search(query, max_results=_RESULTS_PER_QUERY)
        all_results.extend(results)

    # Deduplicate by URL
    seen_urls: set[str] = set()
    unique_results = []
    for r in all_results:
        url = r.get("url", "")
        if url and url not in seen_urls:
            seen_urls.add(url)
            unique_results.append(r)

    log.info(
        "Search results collected",
        extra={"assignment_id": assignment_id, "result_count": len(unique_results)},
    )

    # --- Call Claude to reason over search results ---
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
            "research_plan": {
                "key_research_questions": research_plan.get("key_research_questions", []),
                "discovery_strategy": research_plan.get("discovery_strategy", ""),
            },
            "search_results": [
                {
                    "url": r.get("url", ""),
                    "title": r.get("title", ""),
                    "content": r.get("content", "")[:300],  # was 800 — sufficient for company ID
                }
                for r in unique_results[:15]   # was 40
            ],
        },
        indent=2,
    )

    # Retrying JSON call — a parse failure here yields zero candidates, which
    # skips the entire downstream pipeline, so re-prompt before giving up.
    try:
        parsed = claude.complete_json(
            user_message=user_message,
            system_prompt_path=_PROMPT_FILE,
        )
        if not isinstance(parsed, dict):
            parsed = {"candidate_companies": [], "discovery_notes": "Unexpected response shape"}
    except (ValueError, json.JSONDecodeError):
        log.warning(
            "Stage 2: discovery response unparseable after retries — no candidates",
            extra={"assignment_id": assignment_id},
        )
        parsed = {"candidate_companies": [], "discovery_notes": "Claude response parse failed"}

    candidates_raw = parsed.get("candidate_companies", [])
    discovery_notes = parsed.get("discovery_notes", "")

    # --- Persist candidates to session store ---
    created = candidate_repo.create_batch(assignment_id, candidates_raw)

    # Update working memory
    working_memory.write("discovery_notes", discovery_notes)
    working_memory.write("candidate_count", len(created))
    working_memory.write("current_stage", "discovery")

    log.info(
        "Stage 2 complete",
        extra={
            "assignment_id": assignment_id,
            "candidates_created": len(created),
        },
    )

    return {
        "assignment_id": assignment_id,
        "candidates_created": len(created),
        "stage": "discovery",
        "discovery_notes": discovery_notes,
    }
