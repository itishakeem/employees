"""PersonalizationContext — in-memory struct built from BDR input (never persisted)."""

from dataclasses import dataclass


@dataclass
class PersonalizationContext:
    # Company
    company_name: str
    industry: str
    company_size_estimate: str | None
    recent_activity: str | None

    # Decision Maker
    decision_maker_name: str | None
    decision_maker_role: str
    decision_maker_linkedin: str | None
    decision_maker_email: str | None

    # Business Intelligence — all sourced from BDR, no inference permitted (Principle IX)
    workflow_summary: str
    primary_bottleneck: str
    secondary_bottlenecks: list[str]

    # AI Opportunity
    primary_ai_opportunity: str
    matched_technova_offer: str
    roi_estimate: str | None
    expected_business_outcome: str

    # Campaign Config
    tone: str                    # professional | friendly | assertive
    meeting_booking_url: str
    bdr_confidence_score: float  # 0.0–1.0 from BDS-001
