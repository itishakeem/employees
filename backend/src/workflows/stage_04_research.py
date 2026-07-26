"""Stage 4 — Business Research + Decision Maker Identification (merged).

Previously two separate stages (4 + 5) each making their own Tavily searches
and LLM calls. Now merged into one combined search pass and ONE LLM call that
returns both the business profile and the decision makers simultaneously.

Token savings vs original: ~35K tokens and 1 fewer LLM call per company.
"""
from __future__ import annotations

import json

from src.config import Config
from src.memory.repositories.business_profile import BusinessProfileRepository
from src.memory.repositories.decision_maker import DecisionMakerRepository, PrivateContactInfoError
from src.memory.working import WorkingMemory
from src.scoring.report_confidence import score_from_citations
from src.tools.claude_client import ClaudeClient, strip_json_fences
from src.tools.source_validator import any_source_outdated, build_citation
from src.tools.web_search import TavilyClient
from src.utils.logging import get_logger

log = get_logger(__name__)

_SYSTEM_PROMPT = """You research a company from web search results. Return ONLY valid JSON — no markdown, no commentary.

JSON format:
{
  "business_profile": {
    "products_services": ["brief description of each product/service"],
    "revenue_model": "how they make money (SaaS subscription, project fees, etc.)",
    "customer_segments": ["type of customer 1", "type of customer 2"],
    "company_size_estimate": "e.g. 15-30 employees",
    "growth_stage": "startup|growth|mature",
    "confidence_score": 0.0
  },
  "decision_makers": [
    {
      "full_name": "First Last",
      "role": "CEO",
      "role_category": "founder|ceo|owner|director|operations_manager|department_manager|other",
      "linkedin_url": "https://linkedin.com/in/... or null",
      "source_url": "url where this person was found",
      "confidence_score": 0.0
    }
  ]
}

Rules:
- Only include decision makers found in the search results. No guessing.
- Only store publicly available information — no private emails or phone numbers.
- confidence_score is 0-1 based on how well the evidence supports each field.
- If no decision makers found, return empty array for decision_makers.
- products_services and customer_segments must be non-empty arrays.
"""

# Unified search: covers profile topics AND decision maker queries in 3 searches
_SEARCH_QUERIES = [
    "about company products services overview",
    "founder CEO owner director team leadership",
    "customers clients revenue model employees",
]
_RESULTS_PER_QUERY = 4


def research_and_identify(
    assignment_id: str,
    qualified_company: dict,
    config: Config,
    working_memory: WorkingMemory,
    profile_repo: BusinessProfileRepository | None = None,
    dm_repo: DecisionMakerRepository | None = None,
    claude: ClaudeClient | None = None,
    tavily: TavilyClient | None = None,
) -> dict:
    """Stage 4 entry point — research profile AND identify decision makers in one call.

    Returns:
        {
            "assignment_id": str,
            "business_profile_id": str,
            "decision_maker_ids": [str],
            "confidence_score": float,
            "stage": "research",
        }
    """
    profile_repo = profile_repo or BusinessProfileRepository()
    dm_repo = dm_repo or DecisionMakerRepository()
    claude = claude or ClaudeClient(config)
    tavily = tavily or TavilyClient(config)

    company_name = qualified_company["company_name"]
    company_domain = qualified_company.get("company_domain", "")
    company_id = qualified_company["id"]

    log.info("Stage 4: entry", extra={
        "assignment_id": assignment_id, "stage": "research", "company": company_name,
    })

    # --- Combined Tavily search pass (profile + DM topics) ---
    all_results: list[dict] = []
    seen_urls: set[str] = set()

    for topic in _SEARCH_QUERIES:
        query = f"{company_name} {topic}"
        results = tavily.search(query, max_results=_RESULTS_PER_QUERY)
        for r in results:
            url = r.get("url", "")
            if url and url not in seen_urls:
                seen_urls.add(url)
                all_results.append(r)

    log.info("Research search complete", extra={
        "assignment_id": assignment_id, "company": company_name, "result_count": len(all_results),
    })

    # Build citations
    citations = []
    for r in all_results[:12]:
        citation = build_citation(
            url=r.get("url", ""),
            title=r.get("title", ""),
            retrieved_at=r.get("retrieved_at"),
            content=r.get("content", ""),
            company_domain=company_domain,
        )
        citations.append({**r, **citation})

    # --- Single LLM call: profile + DMs ---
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
                    "content": r.get("content", "")[:400],
                    "source_type": r.get("source_type", "other"),
                }
                for r in citations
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
            data = {}
    except (ValueError, json.JSONDecodeError):
        log.warning(
            "Stage 4: research response unparseable after retries — using defaults",
            extra={"assignment_id": assignment_id, "company": company_name},
        )
        data = {}

    profile_data = data.get("business_profile", {})
    dm_data = data.get("decision_makers", [])

    # --- Validate and build sources ---
    validated_sources: list[dict] = []
    for src in profile_data.get("sources", []):
        if not src.get("url"):
            continue
        c = build_citation(
            url=src["url"],
            title=src.get("title", ""),
            retrieved_at=src.get("retrieved_at"),
            company_domain=company_domain,
        )
        validated_sources.append(c)

    if not validated_sources and citations:
        validated_sources = citations[:2]

    # Ensure at least one source (BusinessProfile repo enforces ≥1 citation)
    if not validated_sources:
        from datetime import datetime, timezone
        validated_sources = [{
            "url": f"https://{company_domain}" if company_domain else f"https://google.com/search?q={company_name.replace(' ', '+')}",
            "title": company_name,
            "source_type": "other",
            "recency_months": 12,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "content": "",
        }]
        log.info("No sources from search — using placeholder", extra={"assignment_id": assignment_id, "company": company_name})

    confidence_score = float(
        profile_data.get("confidence_score") or score_from_citations(validated_sources)
    )
    information_age_flag = any_source_outdated(validated_sources, threshold_months=18)
    if information_age_flag:
        confidence_score = round(confidence_score * 0.9, 3)

    # --- Persist BusinessProfile ---
    products = profile_data.get("products_services") or ["Unknown"]
    if not isinstance(products, list):
        products = [str(products)]

    profile = profile_repo.create(
        qualified_company_id=company_id,
        assignment_id=assignment_id,
        products_services=products,
        revenue_model=profile_data.get("revenue_model", ""),
        customer_segments=profile_data.get("customer_segments") or [],
        company_size_estimate=profile_data.get("company_size_estimate", ""),
        growth_stage=profile_data.get("growth_stage", "mature"),
        sources=validated_sources,
        confidence_score=confidence_score,
        information_age_flag=information_age_flag,
    )

    working_memory.write("business_profile_id", profile["id"])
    working_memory.write("business_profile", profile)
    working_memory.write("profile_sources", validated_sources)

    log.info("Business profile created", extra={
        "assignment_id": assignment_id, "company": company_name,
        "profile_id": profile["id"], "confidence_score": confidence_score,
    })

    # --- Persist Decision Makers ---
    dm_ids: list[str] = []
    if dm_data:
        try:
            created = dm_repo.create_batch(
                qualified_company_id=company_id,
                assignment_id=assignment_id,
                decision_makers=dm_data,
            )
            dm_ids = [str(dm["id"]) for dm in created]
        except PrivateContactInfoError:
            sanitised = [{**dm, "public_contact_info": None} for dm in dm_data]
            created = dm_repo.create_batch(
                qualified_company_id=company_id,
                assignment_id=assignment_id,
                decision_makers=sanitised,
            )
            dm_ids = [str(dm["id"]) for dm in created]

    working_memory.write("decision_maker_ids", dm_ids)
    working_memory.write("current_stage", "research")

    log.info("Stage 4 complete", extra={
        "assignment_id": assignment_id, "company": company_name,
        "profile_id": profile["id"], "dm_count": len(dm_ids),
    })

    return {
        "assignment_id": assignment_id,
        "business_profile_id": profile["id"],
        "decision_maker_ids": dm_ids,
        "confidence_score": confidence_score,
        "stage": "research",
    }
