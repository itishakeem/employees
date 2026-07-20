"""Stage 4 — Business Research.

For a qualified company, runs targeted Tavily searches, validates sources,
calls Claude with stage-04-research.md, builds the BusinessProfile with
SourceCitation[], sets information_age_flag if any source is > 18 months old.
"""
from __future__ import annotations

import json

from src.config import Config
from src.memory.repositories.business_profile import BusinessProfileRepository
from src.memory.working import WorkingMemory
from src.scoring.report_confidence import score_from_citations
from src.tools.claude_client import ClaudeClient
from src.tools.source_validator import any_source_outdated, build_citation, check_source_consistency
from src.tools.web_search import TavilyClient
from src.utils.logging import get_logger

log = get_logger(__name__)

_PROMPT_FILE = "stage-04-research.md"
_SEARCH_TOPICS = [
    "products services offerings",
    "about company overview",
    "customers clients revenue model",
    "team size employees growth",
]
_RESULTS_PER_TOPIC = 5


def research_business_profile(
    assignment_id: str,
    qualified_company: dict,
    config: Config,
    working_memory: WorkingMemory,
    profile_repo: BusinessProfileRepository | None = None,
    claude: ClaudeClient | None = None,
    tavily: TavilyClient | None = None,
) -> dict:
    """Stage 4 entry point — research and build a BusinessProfile.

    Returns:
        {
            "assignment_id": str,
            "business_profile_id": str,
            "confidence_score": float,
            "information_age_flag": bool,
            "source_count": int,
            "stage": "research",
        }
    """
    profile_repo = profile_repo or BusinessProfileRepository()
    claude = claude or ClaudeClient(config)
    tavily = tavily or TavilyClient(config)

    log.info("Stage 4: entry", extra={"assignment_id": assignment_id, "stage": "research", "company": qualified_company["company_name"]})

    company_name = qualified_company["company_name"]
    company_domain = qualified_company.get("company_domain", "")
    company_id = qualified_company["id"]

    # --- Tavily domain-scoped and topical searches ---
    all_results: list[dict] = []
    seen_urls: set[str] = set()

    for topic in _SEARCH_TOPICS:
        query = f"{company_name} {topic}"
        results = tavily.search(
            query,
            max_results=_RESULTS_PER_TOPIC,
            include_domains=[company_domain] if company_domain else None,
        )
        for r in results:
            url = r.get("url", "")
            if url and url not in seen_urls:
                seen_urls.add(url)
                all_results.append(r)

    # Also fetch the company domain directly
    if company_domain:
        fetched = tavily.fetch_url(f"https://{company_domain}/about")
        if fetched.get("url"):
            url = fetched["url"]
            if url not in seen_urls:
                seen_urls.add(url)
                all_results.append(fetched)

    log.info(
        "Research search complete",
        extra={"assignment_id": assignment_id, "company": company_name, "result_count": len(all_results)},
    )

    # Build pre-processed source citations for each result
    enriched_results = []
    for r in all_results[:30]:
        citation = build_citation(
            url=r.get("url", ""),
            title=r.get("title", ""),
            retrieved_at=r.get("retrieved_at"),
            content=r.get("content", ""),
            company_domain=company_domain,
        )
        enriched_results.append({**r, **citation})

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
                    "content": r.get("content", "")[:1000],
                    "source_type": r.get("source_type", "other"),
                    "recency_months": r.get("recency_months", 12),
                }
                for r in enriched_results
            ],
        },
        indent=2,
    )

    raw_response = claude.complete(
        user_message=user_message,
        system_prompt_path=_PROMPT_FILE,
    )

    try:
        profile_data = json.loads(raw_response)
    except json.JSONDecodeError:
        profile_data = {
            "products_services": [],
            "revenue_model": "",
            "customer_segments": [],
            "company_size_estimate": "",
            "growth_stage": "mature",
            "sources": [],
            "confidence_score": 0.0,
            "information_age_flag": False,
            "research_notes": "Response parse failed",
        }

    # Ensure sources have all required fields using our validator
    validated_sources = []
    for src in profile_data.get("sources", []):
        if not src.get("url"):
            continue
        citation = build_citation(
            url=src["url"],
            title=src.get("title", ""),
            retrieved_at=src.get("retrieved_at"),
            company_domain=company_domain,
        )
        # Merge: Claude's values take priority for source_type if explicitly set
        if src.get("source_type") and src["source_type"] != "other":
            citation["source_type"] = src["source_type"]
        if src.get("recency_months") is not None:
            citation["recency_months"] = src["recency_months"]
        validated_sources.append(citation)

    # Fall back to top search result if Claude returned no sources
    if not validated_sources and enriched_results:
        validated_sources = [enriched_results[0]]

    # Compute confidence score from citations
    confidence_score = float(profile_data.get("confidence_score") or score_from_citations(validated_sources))

    # Set information_age_flag
    information_age_flag = (
        bool(profile_data.get("information_age_flag"))
        or any_source_outdated(validated_sources, threshold_months=18)
    )

    # Consistency check (informational only — logged but not blocking)
    is_consistent, conflicts = check_source_consistency(validated_sources)
    if conflicts:
        log.info(
            "Source consistency issues",
            extra={"assignment_id": assignment_id, "company": company_name, "conflicts": conflicts},
        )
        # Reduce confidence by 15% on conflict
        if not is_consistent:
            confidence_score = round(confidence_score * 0.85, 3)

    # --- Persist BusinessProfile ---
    profile = profile_repo.create(
        qualified_company_id=company_id,
        assignment_id=assignment_id,
        products_services=profile_data.get("products_services", []),
        revenue_model=profile_data.get("revenue_model", ""),
        customer_segments=profile_data.get("customer_segments", []),
        company_size_estimate=profile_data.get("company_size_estimate", ""),
        growth_stage=profile_data.get("growth_stage", "mature"),
        sources=validated_sources,
        confidence_score=confidence_score,
        information_age_flag=information_age_flag,
    )

    # Update working memory
    working_memory.write("business_profile_id", profile["id"])
    working_memory.write("business_profile", profile)
    working_memory.write("current_stage", "research")

    log.info(
        "Stage 4 complete",
        extra={
            "assignment_id": assignment_id,
            "company": company_name,
            "profile_id": profile["id"],
            "confidence_score": confidence_score,
            "source_count": len(validated_sources),
        },
    )

    return {
        "assignment_id": assignment_id,
        "business_profile_id": profile["id"],
        "confidence_score": confidence_score,
        "information_age_flag": information_age_flag,
        "source_count": len(validated_sources),
        "stage": "research",
    }
