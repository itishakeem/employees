"""4-factor outreach confidence scorer.

Factors and weights:
  BDR Quality            30 pts — quality of the input BDR
  Personalization Depth  30 pts — richness of PersonalizationContext
  Offer Match            25 pts — relevance of matched TechNova offer
  Decision Maker Clarity 15 pts — completeness of contact information
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from employees.sdr_002.models.personalization import PersonalizationContext


@dataclass
class ConfidenceBreakdown:
    bdr_quality: int
    personalization_depth: int
    offer_match: int
    decision_maker_clarity: int

    @property
    def total(self) -> int:
        return (
            self.bdr_quality
            + self.personalization_depth
            + self.offer_match
            + self.decision_maker_clarity
        )

    def as_dict(self, threshold: int) -> dict[str, Any]:
        return {
            "total": self.total,
            "breakdown": {
                "bdr_quality":            {"score": self.bdr_quality,            "max": 30},
                "personalization_depth":  {"score": self.personalization_depth,  "max": 30},
                "offer_match":            {"score": self.offer_match,            "max": 25},
                "decision_maker_clarity": {"score": self.decision_maker_clarity, "max": 15},
            },
            "threshold": threshold,
            "result": "pass" if self.total >= threshold else "fail",
        }


def _score_bdr_quality(ctx: PersonalizationContext) -> int:
    score = 0
    if ctx.workflow_summary:
        score += 10
    if ctx.primary_bottleneck:
        score += 10
    if ctx.secondary_bottlenecks:
        score += 5
    if ctx.bdr_confidence_score >= 0.7:
        score += 5
    return min(score, 30)


def _score_personalization_depth(ctx: PersonalizationContext) -> int:
    score = 0
    if ctx.primary_ai_opportunity:
        score += 10
    if ctx.expected_business_outcome:
        score += 10
    if ctx.roi_estimate:
        score += 5
    if ctx.recent_activity:
        score += 5
    return min(score, 30)


def _score_offer_match(ctx: PersonalizationContext) -> int:
    if not ctx.matched_technova_offer:
        return 0
    # Base match: offer present
    score = 15
    # Bonus: ROI estimate present (implies offer is quantified)
    if ctx.roi_estimate:
        score += 10
    return min(score, 25)


def _score_decision_maker_clarity(ctx: PersonalizationContext) -> int:
    score = 0
    if ctx.decision_maker_name:
        score += 5
    if ctx.decision_maker_role:
        score += 5
    if ctx.decision_maker_linkedin or ctx.decision_maker_email:
        score += 5
    return min(score, 15)


def compute(ctx: PersonalizationContext, threshold: int = 65) -> ConfidenceBreakdown:
    return ConfidenceBreakdown(
        bdr_quality=_score_bdr_quality(ctx),
        personalization_depth=_score_personalization_depth(ctx),
        offer_match=_score_offer_match(ctx),
        decision_maker_clarity=_score_decision_maker_clarity(ctx),
    )
