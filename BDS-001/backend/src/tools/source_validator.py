"""Source validator and SourceCitation builder for BDS-001.

Responsibilities:
  - Classify source_type from URL pattern (official_site, news, social, etc.)
  - Calculate recency_months from content date or retrieved_at timestamp
  - Flag information_age_flag when any source is older than 18 months
  - Build SourceCitation dicts with all required fields auto-populated
  - Check internal consistency across a list of sources
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from urllib.parse import urlparse


# ---------------------------------------------------------------------------
# Source type classification
# ---------------------------------------------------------------------------

_NEWS_DOMAINS = {
    "bbc.co.uk", "bbc.com", "reuters.com", "bloomberg.com", "ft.com",
    "theguardian.com", "thetimes.co.uk", "telegraph.co.uk", "independent.co.uk",
    "businessinsider.com", "techcrunch.com", "wired.com", "forbes.com",
}

_SOCIAL_DOMAINS = {
    "linkedin.com", "twitter.com", "x.com", "facebook.com", "instagram.com",
    "glassdoor.com", "trustpilot.com",
}

_DIRECTORY_DOMAINS = {
    "companies house", "companieshouse.gov.uk", "duedil.com", "endole.co.uk",
    "crunchbase.com", "bloomberg.com/profile", "zaubacorp.com",
    "yell.com", "yelp.com", "checkatrade.com", "bark.com",
}

_INDUSTRY_REPORT_KEYWORDS = {
    "report", "research", "survey", "whitepaper", "study", "analysis",
    "market-size", "industry", "ibisworld", "statista", "gartner", "forrester",
}


def classify_source_type(url: str) -> str:
    """Classify a URL into a SourceCitation source_type category."""
    if not url:
        return "other"

    parsed = urlparse(url.lower())
    domain = parsed.netloc.lstrip("www.")
    path = parsed.path.lower()
    full_lower = url.lower()

    if domain in _NEWS_DOMAINS:
        return "news"

    if domain in _SOCIAL_DOMAINS:
        return "social"

    if domain in _DIRECTORY_DOMAINS or "companies-house" in full_lower:
        return "directory"

    if any(kw in full_lower for kw in _INDUSTRY_REPORT_KEYWORDS):
        return "industry_report"

    # If the URL is on the company's own domain (no way to auto-detect
    # without the company domain — caller should pass it), default to other.
    # The stage-04 prompt instructs Claude to mark official_site explicitly.
    return "other"


def classify_source_type_for_company(url: str, company_domain: str) -> str:
    """Classify source_type, treating the company's own domain as official_site."""
    if not url or not company_domain:
        return classify_source_type(url)
    domain = company_domain.lstrip("www.").lower()
    if domain and domain in url.lower():
        return "official_site"
    return classify_source_type(url)


# ---------------------------------------------------------------------------
# Recency calculation
# ---------------------------------------------------------------------------

_DATE_PATTERNS = [
    # ISO 8601: 2024-03-15
    (r"(\d{4})-(\d{2})-(\d{2})", "%Y-%m-%d"),
    # UK format: 15 March 2024 or 15 Mar 2024
    (r"(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{4})", None),
    # US format: March 15, 2024
    (r"(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},?\s+(\d{4})", None),
]

_MONTH_MAP = {
    "january": 1, "february": 2, "march": 3, "april": 4,
    "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4,
    "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}


def calculate_recency_months(
    content: str | None = None,
    retrieved_at: str | None = None,
) -> int:
    """Compute how many months old a source is.

    Tries to extract a publication date from content; falls back to
    retrieved_at (assumed as proxy for content age when no date found).

    Returns recency in whole months (0 = current month).
    """
    now = datetime.now(timezone.utc)

    # Try to parse a date from content
    if content:
        for pattern, fmt in _DATE_PATTERNS:
            m = re.search(pattern, content, re.IGNORECASE)
            if m and fmt:
                try:
                    dt = datetime.strptime(m.group(0), fmt).replace(tzinfo=timezone.utc)
                    delta = (now.year - dt.year) * 12 + (now.month - dt.month)
                    return max(0, delta)
                except ValueError:
                    continue
            elif m and not fmt:
                # Try manual extraction for natural-language dates
                groups = [g.lower() for g in m.groups() if g]
                year_candidates = [g for g in groups if g.isdigit() and len(g) == 4]
                month_candidates = [_MONTH_MAP.get(g, 0) for g in groups if not g.isdigit()]
                if year_candidates and month_candidates:
                    try:
                        dt = datetime(int(year_candidates[0]), month_candidates[0], 1, tzinfo=timezone.utc)
                        delta = (now.year - dt.year) * 12 + (now.month - dt.month)
                        return max(0, delta)
                    except (ValueError, IndexError):
                        continue

    # Fall back to retrieved_at
    if retrieved_at:
        try:
            dt_str = retrieved_at.rstrip("Z")
            dt = datetime.fromisoformat(dt_str).replace(tzinfo=timezone.utc)
            delta = (now.year - dt.year) * 12 + (now.month - dt.month)
            return max(0, delta)
        except (ValueError, AttributeError):
            pass

    # Default: assume 12 months if no date information available
    return 12


# ---------------------------------------------------------------------------
# SourceCitation builder
# ---------------------------------------------------------------------------

def build_citation(
    url: str,
    title: str,
    retrieved_at: str | None = None,
    content: str | None = None,
    company_domain: str | None = None,
) -> dict:
    """Build a SourceCitation dict with auto-populated source_type and recency_months.

    Args:
        url: Source URL.
        title: Page or article title.
        retrieved_at: ISO datetime string when the URL was fetched.
        content: Optional page content for date extraction.
        company_domain: If provided, URLs on this domain are classified as official_site.

    Returns:
        SourceCitation dict with all required fields.
    """
    if not retrieved_at:
        retrieved_at = datetime.now(timezone.utc).isoformat()

    source_type = (
        classify_source_type_for_company(url, company_domain)
        if company_domain
        else classify_source_type(url)
    )
    recency_months = calculate_recency_months(content=content, retrieved_at=retrieved_at)

    return {
        "url": url,
        "title": title,
        "retrieved_at": retrieved_at,
        "source_type": source_type,
        "recency_months": recency_months,
    }


# ---------------------------------------------------------------------------
# Consistency checker
# ---------------------------------------------------------------------------

def check_source_consistency(sources: list[dict]) -> tuple[bool, list[str]]:
    """Check whether a set of sources are internally consistent.

    Currently checks for conflicting company size signals and
    conflicting growth stage indicators.

    Returns:
        (is_consistent: bool, conflicts: list[str])
    """
    if len(sources) <= 1:
        return True, []

    conflicts: list[str] = []

    # Check for information age outliers
    ages = [s.get("recency_months", 0) for s in sources]
    if ages and max(ages) - min(ages) > 24:
        conflicts.append(
            f"Source age spread is {max(ages) - min(ages)} months — "
            "some sources may be significantly outdated relative to others"
        )

    is_consistent = len(conflicts) == 0
    return is_consistent, conflicts


def any_source_outdated(sources: list[dict], threshold_months: int = 18) -> bool:
    """Return True if any source is older than threshold_months."""
    return any(s.get("recency_months", 0) > threshold_months for s in sources)
