"""Overall report confidence score aggregator for BDS-001.

Computes a weighted average of all component confidence scores in an
assembled Business Discovery Report, weighted by the business importance
of each section.
"""
from __future__ import annotations

# Section weights must sum to 1.0
_SECTION_WEIGHTS: dict[str, float] = {
    "company_overview":         0.15,
    "business_operations":      0.10,
    "decision_makers":          0.10,
    "workflow_analysis":        0.15,
    "bottleneck_analysis":      0.20,
    "ai_opportunity_analysis":  0.15,
    "recommended_digital_employee": 0.10,
    "roi_estimate":             0.05,
}

assert abs(sum(_SECTION_WEIGHTS.values()) - 1.0) < 1e-9, "Section weights must sum to 1.0"


def aggregate_report_confidence(report: dict) -> float:
    """Compute overall_confidence_score for an assembled report dict.

    Each section contributes its confidence_score weighted by the section's
    business importance. Sections without a confidence_score field are
    excluded from the weighted average (weight redistributed proportionally).

    Returns a float in [0.0, 1.0].
    """
    total_weight = 0.0
    weighted_sum = 0.0

    for section, weight in _SECTION_WEIGHTS.items():
        section_data = report.get(section)
        if not section_data:
            continue

        # For array sections (decision_makers, bottleneck_analysis, etc.)
        # use the average confidence across all items
        if isinstance(section_data, list):
            scores = [
                item.get("confidence_score")
                for item in section_data
                if isinstance(item, dict) and item.get("confidence_score") is not None
            ]
            if not scores:
                continue
            score = sum(scores) / len(scores)
        elif isinstance(section_data, dict):
            score = section_data.get("confidence_score")
            if score is None:
                continue
        else:
            continue

        weighted_sum += float(score) * weight
        total_weight += weight

    if total_weight == 0.0:
        return 0.0

    # Normalise for sections that had no confidence score
    return round(weighted_sum / total_weight, 3)


def score_from_citations(citations: list[dict]) -> float:
    """Compute confidence score for a single entity from its SourceCitation list.

    Uses the 5-factor formula from research.md §Decision 2.
    """
    if not citations:
        return 0.0

    # Factor 1: source count (weight 0.30)
    n = len(citations)
    source_count_score = min(n / 3.0, 1.0)   # 1→0.33, 2→0.67, 3+→1.0

    # Factor 2: recency (weight 0.25)
    recency_scores = []
    for c in citations:
        months = c.get("recency_months", 12)
        if months < 6:
            recency_scores.append(1.0)
        elif months < 18:
            recency_scores.append(0.7)
        elif months < 36:
            recency_scores.append(0.4)
        else:
            recency_scores.append(0.1)
    source_recency_score = sum(recency_scores) / len(recency_scores)

    # Factor 3: credibility (weight 0.25)
    credibility_map = {
        "official_site":    1.0,
        "news":             0.8,
        "industry_report":  0.8,
        "directory":        0.6,
        "social":           0.5,
        "other":            0.2,
    }
    cred_scores = [
        credibility_map.get(c.get("source_type", "other"), 0.2) for c in citations
    ]
    source_credibility_score = sum(cred_scores) / len(cred_scores)

    # Factor 4: internal consistency (weight 0.15)
    # Defaults to 1.0 (consistent); callers set to 0.5 or 0.0 on conflict
    internal_consistency_score = 1.0  # override in Stage-specific callers

    # Factor 5: evidence completeness (weight 0.05)
    # All required fields present = 1.0; computed from citation completeness
    required_fields = {"url", "title", "retrieved_at", "source_type", "recency_months"}
    completeness_scores = [
        len(required_fields & set(c.keys())) / len(required_fields) for c in citations
    ]
    evidence_completeness_score = sum(completeness_scores) / len(completeness_scores)

    score = (
        source_count_score        * 0.30 +
        source_recency_score      * 0.25 +
        source_credibility_score  * 0.25 +
        internal_consistency_score * 0.15 +
        evidence_completeness_score * 0.05
    )
    return round(min(max(score, 0.0), 1.0), 3)
