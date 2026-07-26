"""Company priority scorer for BDS-001.

Scores a QualifiedCompany candidate on business potential to determine
which companies should be researched first within a discovery assignment.

Scoring dimensions (summing to 1.0):
  - ICP match signal (0.40): Alignment with ICP industries, regions, size
  - Digital presence (0.25): Quality and recency of web presence
  - Industry growth signal (0.20): Search-result signals of active operations
  - Company size fit (0.15): How well size matches ICP size_range
"""
from __future__ import annotations

import math


def score_company(
    candidate: dict,
    icp: dict,
) -> float:
    """Compute a priority score (0.0–1.0) for a candidate company.

    Args:
        candidate: CandidateCompany or QualifiedCompany dict with fields:
            icp_match_signal ("high" | "medium" | "low"),
            apparent_industry, apparent_region, size_signal, company_domain.
        icp: Active ICP definition dict with target_industries, target_regions,
            size_range_min, size_range_max, business_model_types.

    Returns:
        Float priority score 0.0–1.0 (higher = research first).
    """
    icp_match = _score_icp_match(candidate, icp)
    digital = _score_digital_presence(candidate)
    growth = _score_growth_signal(candidate)
    size = _score_size_fit(candidate, icp)

    score = (
        icp_match * 0.40
        + digital * 0.25
        + growth * 0.20
        + size * 0.15
    )
    return round(min(max(score, 0.0), 1.0), 3)


# ---------------------------------------------------------------------------
# Sub-scorers
# ---------------------------------------------------------------------------

def _score_icp_match(candidate: dict, icp: dict) -> float:
    """Score ICP alignment using the Claude-assessed icp_match_signal plus hard checks."""
    # Primary signal from Claude (Stage 2 prompt outputs this)
    signal_map = {"high": 1.0, "medium": 0.6, "low": 0.2}
    claude_signal = signal_map.get(candidate.get("icp_match_signal", "low"), 0.2)

    # Hard checks: industry and region presence in ICP lists
    industry_ok = _industry_in_icp(candidate.get("apparent_industry", ""), icp)
    region_ok = _region_in_icp(candidate.get("apparent_region", ""), icp)

    # Blend: Claude signal carries 70%, hard checks 30%
    hard_score = (0.5 if industry_ok else 0.0) + (0.5 if region_ok else 0.0)
    return claude_signal * 0.70 + hard_score * 0.30


def _score_digital_presence(candidate: dict) -> float:
    """Score digital presence from domain and source quality."""
    domain = candidate.get("company_domain", "")
    source_url = candidate.get("source_url", "")

    score = 0.0
    if domain and "." in domain:
        score += 0.5  # has a domain

    if source_url:
        # Official site or LinkedIn are higher-credibility sources
        if any(sig in source_url for sig in [domain, "linkedin.com", "companies house", "gov.uk"]):
            score += 0.5
        else:
            score += 0.3  # some web presence but indirect source

    return min(score, 1.0)


def _score_growth_signal(candidate: dict) -> float:
    """Score operational activity signals from size_signal and source content."""
    size_signal = candidate.get("size_signal", "").lower()

    # Presence of size signal at all = operational signal
    if not size_signal:
        return 0.3  # no information, neutral-low

    # Positive signals: growing, hiring, recent activity
    positive_keywords = {"hiring", "growing", "expanded", "launched", "founded", "new"}
    if any(kw in size_signal for kw in positive_keywords):
        return 0.9

    # Generic employee count = baseline operational signal
    if any(char.isdigit() for char in size_signal):
        return 0.7

    return 0.4


def _score_size_fit(candidate: dict, icp: dict) -> float:
    """Score how well the size signal matches the ICP size range."""
    size_min = icp.get("size_range_min")
    size_max = icp.get("size_range_max")

    if size_min is None and size_max is None:
        return 0.8  # ICP has no size constraint → any size acceptable

    size_signal = candidate.get("size_signal", "")

    # Try to extract a numeric employee count from the signal
    estimated_size = _extract_size_estimate(size_signal)
    if estimated_size is None:
        return 0.5  # Unknown size → neutral

    in_range = (
        (size_min is None or estimated_size >= size_min)
        and (size_max is None or estimated_size <= size_max)
    )
    if in_range:
        return 1.0

    # Penalise proportionally to how far outside the range
    if size_min and estimated_size < size_min:
        ratio = estimated_size / size_min
    else:
        ratio = size_max / estimated_size if size_max else 1.0

    return round(max(0.0, min(ratio, 1.0)), 3)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _industry_in_icp(apparent_industry: str, icp: dict) -> bool:
    if not apparent_industry:
        return False
    target = [i.lower() for i in icp.get("target_industries", [])]
    return any(t in apparent_industry.lower() or apparent_industry.lower() in t for t in target)


def _region_in_icp(apparent_region: str, icp: dict) -> bool:
    if not apparent_region:
        return False
    target = [r.lower() for r in icp.get("target_regions", [])]
    return any(t in apparent_region.lower() or apparent_region.lower() in t for t in target)


def _extract_size_estimate(size_signal: str) -> int | None:
    """Extract a numeric employee count estimate from a natural-language string."""
    import re

    # Match patterns like "50-100 employees", "~200", "500+", "10 to 50"
    patterns = [
        r"(\d+)\s*[-–to]+\s*(\d+)\s*employ",  # range: "50-100 employees"
        r"(\d+)\+?\s*employ",                   # lower bound: "50+ employees"
        r"~\s*(\d+)",                            # approximate: "~200"
        r"(\d+)\s*staff",                        # "100 staff"
    ]

    for pat in patterns:
        m = re.search(pat, size_signal, re.IGNORECASE)
        if m:
            nums = [int(x) for x in m.groups() if x is not None]
            return int(sum(nums) / len(nums))  # average for ranges

    # Fallback: extract any standalone number
    m = re.search(r"\b(\d{1,5})\b", size_signal)
    if m:
        return int(m.group(1))

    return None
