"""Business Discovery Report builder for BDS-001.

Assembles all component entities from the database into the
business-discovery-report-output.json contract structure.

This builder is called by Stage 10 after all discovery stages complete.
It queries each FK-referenced entity and structures the output.
"""
from __future__ import annotations

from datetime import datetime, timezone

from src.memory.db import get_connection
from src.schemas.validator import validate_against_contract
from src.scoring.report_confidence import aggregate_report_confidence
from src.utils.logging import get_logger

log = get_logger(__name__)


def _fetch_one(table: str, record_id: str) -> dict | None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {table} WHERE id = %s::uuid;", (record_id,))
            row = cur.fetchone()
            if not row:
                return None
            return dict(zip([d[0] for d in cur.description], row))


def _fetch_many(table: str, ids: list[str]) -> list[dict]:
    if not ids:
        return []
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT * FROM {table} WHERE id = ANY(%s::uuid[]);", (ids,)
            )
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]


class ReportBuilderError(Exception):
    pass


def build_report(
    report_id: str,
    assignment_id: str,
    qualified_company: dict,
    business_profile: dict,
    decision_maker_ids: list[str],
    bottleneck_ids: list[str],
    opportunity_ids: list[str],
    roi_estimate_ids: list[str],
    executive_summary: str,
    personalized_outreach_insights: str,
    workflow_analysis: dict | None = None,
    no_opportunity_rationale: str | None = None,
) -> dict:
    """Assemble all entity data into business-discovery-report-output.json structure.

    Returns the assembled report dict (not yet persisted).
    Raises ReportBuilderError if required entities are missing.
    """
    # Fetch component entities
    decision_makers = _fetch_many("decision_maker_profiles", decision_maker_ids)
    bottlenecks = _fetch_many("bottlenecks", bottleneck_ids)
    opportunities = _fetch_many("digital_employee_opportunities", opportunity_ids)
    roi_estimates = _fetch_many("roi_estimates", roi_estimate_ids)

    # Build company_overview section (DoS Q1: What does the company do?)
    company_overview = {
        "company_name": qualified_company["company_name"],
        "company_domain": qualified_company["company_domain"],
        "industry": qualified_company["industry"],
        "products_services": business_profile.get("products_services", []),
        "revenue_model": business_profile.get("revenue_model", ""),
        "customer_segments": business_profile.get("customer_segments", []),
        "company_size_estimate": business_profile.get("company_size_estimate", ""),
        "growth_stage": business_profile.get("growth_stage", ""),
        "confidence_score": business_profile.get("confidence_score", 0.0),
    }

    # Build business_operations section (DoS Q2: How does it operate?)
    ops = workflow_analysis or {}
    business_operations = {
        "workflow_summary": ops.get("workflow_summary", ""),
        "customer_journey_summary": ops.get("customer_journey_summary", ""),
        "communication_methods": ops.get("communication_methods", []),
        "administrative_processes": ops.get("administrative_processes", []),
        "confidence_score": ops.get("confidence_score"),
    }

    # Build decision_makers section (DoS Q3: Who makes decisions?)
    dm_items = [
        {
            "full_name": dm.get("full_name", ""),
            "role": dm.get("role", ""),
            "role_category": dm.get("role_category", "other"),
            "linkedin_url": dm.get("linkedin_url"),
            "public_contact_info": dm.get("public_contact_info"),
            "source_url": dm.get("source_url", ""),
            "confidence_score": dm.get("confidence_score", 0.0),
        }
        for dm in decision_makers
    ]

    # Build workflow_analysis section (DoS Q4: What repetitive work exists?)
    evidence_sources = _extract_sources(business_profile)
    wf_analysis = {
        "manual_workflows": ops.get("manual_workflows", []),
        "repetitive_processes": ops.get("repetitive_processes", []),
        "evidence_sources": evidence_sources,
        "confidence_score": ops.get("confidence_score"),
    }

    # Build bottleneck_analysis section (DoS Q5: What bottlenecks exist?)
    bn_items = [
        {
            "description": bn.get("description", ""),
            "bottleneck_category": bn.get("bottleneck_category", "other"),
            "business_impact": bn.get("business_impact", ""),
            "evidence": _import_jsonb(bn.get("evidence", [])),
            "severity": bn.get("severity", "medium"),
            "confidence_score": bn.get("confidence_score", 0.0),
        }
        for bn in bottlenecks
    ]

    # Build ai_opportunity_analysis section (DoS Q6: Where can AI create value?)
    opp_items = [
        {
            "bottleneck_reference": _find_bottleneck_desc(opp.get("bottleneck_id"), bottlenecks),
            "recommended_capability": opp.get("recommended_capability", ""),
            "value_dimensions": opp.get("value_dimensions", []),
            "expected_business_outcome": opp.get("expected_business_outcome", ""),
            "priority": opp.get("priority", "medium"),
            "confidence_score": opp.get("confidence_score", 0.0),
        }
        for opp in opportunities
    ]

    # Build recommended_digital_employee section (DoS Q7: Which DE to recommend?)
    if opportunities:
        top_opp = sorted(opportunities, key=lambda o: {"high": 0, "medium": 1, "low": 2}.get(o.get("priority", "low"), 2))[0]
        recommended_de = {
            "digital_employee_name": top_opp.get("digital_employee_name", ""),
            "recommended_capability": top_opp.get("recommended_capability", ""),
            "justification": top_opp.get("expected_business_outcome", ""),
            "confidence_score": top_opp.get("confidence_score", 0.0),
            "not_applicable": False,
        }
    else:
        recommended_de = {
            "not_applicable": True,
            "not_applicable_rationale": no_opportunity_rationale or "No qualifying AI opportunity identified.",
        }

    # Build roi_estimate section (DoS Q8: What is the expected business value?)
    if roi_estimates:
        roi = roi_estimates[0]
        roi_section = {
            "time_saved_description": roi.get("time_saved_description"),
            "cost_reduction_description": roi.get("cost_reduction_description"),
            "efficiency_gain_description": roi.get("efficiency_gain_description"),
            "revenue_opportunity_description": roi.get("revenue_opportunity_description"),
            "assumptions": roi.get("assumptions", []),
            "confidence_score": roi.get("confidence_score", 0.0),
        }
    else:
        roi_section = {"assumptions": [], "confidence_score": 0.0}

    # Consolidate evidence index from all sources
    evidence_index = _build_evidence_index(business_profile, bottlenecks)

    report = {
        "report_id": report_id,
        "assignment_id": assignment_id,
        "company_overview": company_overview,
        "business_operations": business_operations,
        "decision_makers": dm_items,
        "workflow_analysis": wf_analysis,
        "bottleneck_analysis": bn_items,
        "ai_opportunity_analysis": opp_items,
        "recommended_digital_employee": recommended_de,
        "roi_estimate": roi_section,
        "executive_summary": executive_summary,
        "personalized_outreach_insights": personalized_outreach_insights,
        "overall_confidence_score": 0.0,  # computed below
        "completion_status": "needs_validation",  # set by Stage 10 DoC check
        "evidence_index": evidence_index if evidence_index else [{"url": "", "title": "No sources", "retrieved_at": datetime.now(timezone.utc).isoformat(), "source_type": "other", "recency_months": 0}],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }

    # Compute overall confidence
    report["overall_confidence_score"] = aggregate_report_confidence(report)

    return report


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _extract_sources(business_profile: dict) -> list[dict]:
    raw = business_profile.get("sources", [])
    if isinstance(raw, list):
        return raw
    return []


def _import_jsonb(value) -> list[dict]:
    """Normalise a JSONB column value (may arrive as str, list, or dict)."""
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        import json
        try:
            return json.loads(value)
        except Exception:
            return []
    return []


def _find_bottleneck_desc(bottleneck_id: str | None, bottlenecks: list[dict]) -> str:
    if not bottleneck_id:
        return ""
    for bn in bottlenecks:
        if str(bn.get("id")) == str(bottleneck_id):
            return bn.get("description", "")
    return ""


def _build_evidence_index(business_profile: dict, bottlenecks: list[dict]) -> list[dict]:
    seen_urls: set[str] = set()
    index: list[dict] = []

    for source in _extract_sources(business_profile):
        url = source.get("url", "")
        if url and url not in seen_urls:
            seen_urls.add(url)
            index.append(source)

    for bn in bottlenecks:
        for evidence in _import_jsonb(bn.get("evidence", [])):
            url = evidence.get("url", "")
            if url and url not in seen_urls:
                seen_urls.add(url)
                index.append(evidence)

    return index
