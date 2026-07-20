"""5-factor confidence score calculator for BDS-001.

This module provides the canonical compute_confidence() function used by
all stage-level workflows to score entities from their SourceCitation lists.

Formula:
    score = source_count×0.30 + recency×0.25 + credibility×0.25
            + consistency×0.15 + completeness×0.05

This re-exports the logic already present in src/scoring/report_confidence.py
under the compute_confidence() name required by tasks.md T075.
"""
from __future__ import annotations

from src.scoring.report_confidence import score_from_citations as _score_from_citations

_CREDIBILITY_MAP = {
    "official_site": 1.0,
    "news": 0.8,
    "industry_report": 0.8,
    "directory": 0.6,
    "social": 0.5,
    "other": 0.2,
    "unknown": 0.2,
}


def compute_confidence(sources: list[dict]) -> float:
    """Compute a confidence score [0.0–1.0] from a list of SourceCitation dicts.

    Args:
        sources: List of SourceCitation dicts with fields:
            url, title, retrieved_at, source_type, recency_months.

    Returns:
        Float confidence score rounded to 3 decimal places.
    """
    return _score_from_citations(sources)


def credibility_score(source_type: str) -> float:
    """Return the credibility weight for a given source_type."""
    return _CREDIBILITY_MAP.get(source_type, 0.2)
