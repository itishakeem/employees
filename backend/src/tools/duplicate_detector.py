"""Duplicate detector for BDS-001 company discovery.

Two-pass detection strategy:
  Pass 1 — Exact domain match via episodic.get_by_domain()
  Pass 2 — Fuzzy name match via episodic.get_by_name_fuzzy() (rapidfuzz token_sort_ratio ≥ 0.85)

Returns a DuplicateResult indicating whether the candidate is a new discovery
or a duplicate of a previously researched company.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from src.memory.episodic import EpisodicMemory
from src.utils.logging import get_logger

log = get_logger(__name__)

MatchType = Literal["none", "domain_exact", "name_fuzzy"]


@dataclass
class DuplicateResult:
    is_duplicate: bool
    match_type: MatchType
    prior_discovery_id: str | None
    prior_company_name: str | None
    match_score: float  # 0.0 for no match, 1.0 for exact domain


def detect_duplicate(
    company_name: str,
    company_domain: str,
    industry: str | None = None,
    episodic: EpisodicMemory | None = None,
    fuzzy_threshold: float = 0.85,
) -> DuplicateResult:
    """Check if this company has been previously researched.

    Args:
        company_name: Display name of the candidate company.
        company_domain: Web domain (e.g. "acmecorp.co.uk").
        industry: Optional industry hint for narrowing fuzzy search.
        episodic: EpisodicMemory instance (created if not injected).
        fuzzy_threshold: Minimum rapidfuzz token_sort_ratio to declare fuzzy match.

    Returns:
        DuplicateResult with match details.
    """
    mem = episodic or EpisodicMemory()

    # --- Pass 1: Exact domain match ---
    if company_domain:
        existing = mem.get_by_domain(company_domain)
        if existing:
            log.info(
                "Duplicate detected (domain)",
                extra={"domain": company_domain, "prior_id": existing.get("id")},
            )
            return DuplicateResult(
                is_duplicate=True,
                match_type="domain_exact",
                prior_discovery_id=existing.get("id"),
                prior_company_name=existing.get("company_name"),
                match_score=1.0,
            )

    # --- Pass 2: Fuzzy name match ---
    if company_name:
        fuzzy_matches = mem.get_by_name_fuzzy(
            company_name,
            industry=industry,
            threshold=fuzzy_threshold,
        )
        if fuzzy_matches:
            # get_by_name_fuzzy returns list sorted by score descending
            best = fuzzy_matches[0]
            score = best.get("_match_score", fuzzy_threshold)
            log.info(
                "Duplicate detected (fuzzy)",
                extra={
                    "company_name": company_name,
                    "matched_to": best.get("company_name"),
                    "score": score,
                },
            )
            return DuplicateResult(
                is_duplicate=True,
                match_type="name_fuzzy",
                prior_discovery_id=best.get("id"),
                prior_company_name=best.get("company_name"),
                match_score=score,
            )

    return DuplicateResult(
        is_duplicate=False,
        match_type="none",
        prior_discovery_id=None,
        prior_company_name=None,
        match_score=0.0,
    )
