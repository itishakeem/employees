"""Tavily Search API client for BDS-001.

Returns structured SourceCitation-compatible dicts for use in confidence
scoring and evidence tracking. Falls back to direct URL fetch when a
specific page URL is known.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import httpx
from tavily import TavilyClient as _TavilySDK

from src.config import Config

_SOURCE_TYPE_MAP = {
    "linkedin.com": "social",
    "facebook.com": "social",
    "twitter.com": "social",
    "x.com": "social",
    "crunchbase.com": "directory",
    "bloomberg.com": "news",
    "reuters.com": "news",
    "afr.com.au": "news",
    "smh.com.au": "news",
    "theaustralian.com.au": "news",
    "businessnews.com.au": "news",
}

_DEFAULT_SOURCE_TYPE = "other"


def _classify_source_type(url: str) -> str:
    for domain, stype in _SOURCE_TYPE_MAP.items():
        if domain in url:
            return stype
    # Company's own domain is best classified by the caller with ICP context;
    # fall back to "directory" for anything that looks like a business listing
    if any(x in url for x in ["yelp.", "yellow", "truelocal", "hotfrog", ".gov."]):
        return "directory"
    return _DEFAULT_SOURCE_TYPE


def _to_citation(result: dict[str, Any]) -> dict:
    """Convert a Tavily result dict to a SourceCitation-compatible dict."""
    url = result.get("url", "")
    published = result.get("published_date")
    retrieved_at = datetime.now(timezone.utc).isoformat()

    if published:
        try:
            pub_dt = datetime.fromisoformat(published.rstrip("Z"))
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            recency_months = max(0, int((now - pub_dt).days / 30))
        except (ValueError, TypeError):
            recency_months = 12
    else:
        recency_months = 12  # unknown = treat as 1 year

    return {
        "url": url,
        "title": result.get("title", ""),
        "content": result.get("content", ""),
        "source_type": _classify_source_type(url),
        "recency_months": recency_months,
        "retrieved_at": retrieved_at,
    }


class TavilyClient:
    def __init__(self, config: Config) -> None:
        self._sdk = _TavilySDK(api_key=config.tavily_api_key)

    def search(
        self,
        query: str,
        max_results: int = 5,
        include_domains: list[str] | None = None,
        exclude_domains: list[str] | None = None,
    ) -> list[dict]:
        """Perform a web search and return SourceCitation-compatible dicts."""
        kwargs: dict[str, Any] = {
            "query": query,
            "max_results": max_results,
            "search_depth": "basic",   # "basic" is faster; "advanced" can hang on slow networks
            "timeout": 30,             # 30-second hard cap per query
        }
        if include_domains:
            kwargs["include_domains"] = include_domains
        if exclude_domains:
            kwargs["exclude_domains"] = exclude_domains

        response = self._sdk.search(**kwargs)
        return [_to_citation(r) for r in response.get("results", [])]

    def domain_search(self, company_domain: str, topic: str, max_results: int = 3) -> list[dict]:
        """Search for information about a topic scoped to a specific company domain."""
        query = f"site:{company_domain} {topic}"
        return self.search(query, max_results=max_results)

    def fetch_url(self, url: str) -> dict:
        """Directly fetch and extract content from a known URL (Tavily extract endpoint)."""
        try:
            result = self._sdk.extract(urls=[url])
            pages = result.get("results", [])
            if pages:
                page = pages[0]
                return {
                    "url": url,
                    "content": page.get("raw_content", ""),
                    "retrieved_at": datetime.now(timezone.utc).isoformat(),
                }
        except Exception:
            pass

        # Fallback: lightweight httpx fetch (plain text, no JS rendering)
        try:
            resp = httpx.get(url, timeout=10, follow_redirects=True)
            return {
                "url": url,
                "content": resp.text[:10_000],
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
            }
        except Exception as exc:
            return {
                "url": url,
                "content": "",
                "error": str(exc),
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
            }
