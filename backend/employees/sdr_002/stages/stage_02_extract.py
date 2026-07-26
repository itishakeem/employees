"""Stage 2 — PersonalizationContext Extraction.

Builds a PersonalizationContext from the validated BDR data dict produced by
stage_01_validate. Every field MUST be sourced from the BDR — no inference.
Fields without a BDR source are set to None.
"""
from __future__ import annotations

from typing import Any

from src.config import Config
from src.utils.logging import get_logger
from employees.sdr_002.memory.semantic import find_best_offer
from employees.sdr_002.models.personalization import PersonalizationContext

log = get_logger(__name__)


def _build_roi_estimate(roi_estimates: list[dict[str, Any]]) -> str | None:
    """Combine the first available ROI description into a single qualified string."""
    for roi in roi_estimates:
        for field in (
            "time_saved_description",
            "efficiency_gain_description",
            "cost_reduction_description",
            "revenue_opportunity_description",
        ):
            val = roi.get(field)
            if val:
                return val
    return None


def _build_workflow_summary(profile: dict[str, Any]) -> str:
    """Return digital_presence_summary or synthesise one from profile fields."""
    summary = profile.get("digital_presence_summary") or ""
    if summary.strip():
        return summary
    parts: list[str] = []
    products = profile.get("products_services")
    if products:
        items = ", ".join(products) if isinstance(products, list) else str(products)
        parts.append(f"Offers {items}")
    segments = profile.get("customer_segments")
    if segments:
        segs = ", ".join(segments) if isinstance(segments, list) else str(segments)
        parts.append(f"serving {segs}")
    revenue = profile.get("revenue_model")
    if revenue:
        parts.append(f"via {revenue}")
    return ". ".join(parts) if parts else ""


def _primary_decision_maker(decision_makers: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Select the highest-confidence decision maker."""
    if not decision_makers:
        return None
    return max(decision_makers, key=lambda dm: float(dm.get("confidence_score", 0)))


def extract_context(
    bdr_data: dict[str, Any],
    campaign_settings: dict[str, Any],
    config: Config,
) -> PersonalizationContext:
    """Build PersonalizationContext from validated BDR data."""
    bdr = bdr_data["bdr"]
    company = bdr_data["company"]
    profile = bdr_data["business_profile"]
    bottlenecks = bdr_data["bottlenecks"]
    opportunities = bdr_data["opportunities"]
    roi_estimates = bdr_data["roi_estimates"]

    primary_bottleneck = bottlenecks[0] if bottlenecks else None
    secondary_bottlenecks = [b["description"] for b in bottlenecks[1:]]
    primary_opportunity = opportunities[0] if opportunities else None

    dm = _primary_decision_maker(bdr_data["decision_makers"])
    dm_name: str | None = dm.get("full_name") if dm else None
    dm_role: str = (dm.get("role") if dm else None) or "Decision Maker"
    dm_linkedin: str | None = dm.get("linkedin_url") if dm else None
    dm_email: str | None = dm.get("public_contact_info") if dm else None

    industry = company.get("industry", "")
    primary_bottleneck_desc = (
        primary_bottleneck["description"] if primary_bottleneck else ""
    )
    offer = find_best_offer(industry, primary_bottleneck_desc)

    ctx = PersonalizationContext(
        # Company
        company_name=company["company_name"],
        industry=industry,
        company_size_estimate=profile.get("company_size_estimate"),
        recent_activity=None,  # Not stored in current schema; set None per invariant

        # Decision Maker
        decision_maker_name=dm_name,
        decision_maker_role=dm_role,
        decision_maker_linkedin=dm_linkedin,
        decision_maker_email=dm_email,

        # Business Intelligence
        workflow_summary=_build_workflow_summary(profile),
        primary_bottleneck=primary_bottleneck_desc,
        secondary_bottlenecks=secondary_bottlenecks,

        # AI Opportunity
        primary_ai_opportunity=(
            primary_opportunity["recommended_capability"] if primary_opportunity else ""
        ),
        matched_technova_offer=offer["name"] if offer else "",
        roi_estimate=_build_roi_estimate(roi_estimates),
        expected_business_outcome=(
            primary_opportunity["expected_business_outcome"] if primary_opportunity else ""
        ),

        # Campaign Config
        tone=campaign_settings.get("tone", "professional"),
        meeting_booking_url=campaign_settings.get(
            "meeting_booking_url", config.sdr_meeting_booking_url
        ),
        bdr_confidence_score=float(bdr.get("overall_confidence_score", 0.0)),
    )

    log.info(
        "Stage 2: PersonalizationContext extracted",
        extra={
            "company": ctx.company_name,
            "dm_name": ctx.decision_maker_name,
            "offer": ctx.matched_technova_offer,
            "roi": ctx.roi_estimate,
        },
    )
    return ctx
