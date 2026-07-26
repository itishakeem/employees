"""Stage 10 — Report Compilation and Definition-of-Completion (DoC) check.

Performs the final gate check against 10 DoC criteria, assembles the
Business Discovery Report via report_builder, triggers the Markdown
renderer, and persists the report to business_discovery_reports.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from src.memory.db import get_connection
from src.reports.markdown_renderer import render_report
from src.reports.report_builder import build_report
from src.utils.logging import get_logger

log = get_logger(__name__)

# ---------------------------------------------------------------------------
# Definition of Completion criteria
# ---------------------------------------------------------------------------

_DOC_CRITERIA = [
    "company_overview_populated",
    "business_operations_populated",
    "at_least_one_decision_maker",
    "workflow_analysis_populated",
    "at_least_one_bottleneck",
    "ai_opportunity_or_no_opportunity_rationale",
    "recommended_de_or_not_applicable",
    "roi_estimate_or_na",
    "executive_summary_provided",
    "personalized_outreach_provided",
]

CompletionStatus = str  # "complete" | "needs_validation" | "incomplete"


def _check_doc(report: dict) -> tuple[CompletionStatus, dict[str, bool]]:
    """Evaluate the 10 DoC criteria against an assembled report dict.

    Returns (completion_status, {criterion: pass/fail}) where
    completion_status is 'complete' if all 10 pass, else 'needs_validation'
    if >= 7 pass, else 'incomplete'.
    """
    co = report.get("company_overview", {})
    ops = report.get("business_operations", {})
    dms = report.get("decision_makers", [])
    wfa = report.get("workflow_analysis", {})
    bns = report.get("bottleneck_analysis", [])
    opps = report.get("ai_opportunity_analysis", [])
    rde = report.get("recommended_digital_employee", {})
    roi = report.get("roi_estimate", {})

    results: dict[str, bool] = {
        "company_overview_populated": bool(
            co.get("company_name") and co.get("industry") and co.get("products_services")
        ),
        "business_operations_populated": bool(
            ops.get("workflow_summary") or ops.get("administrative_processes")
        ),
        "at_least_one_decision_maker": len(dms) >= 1,
        "workflow_analysis_populated": bool(
            wfa.get("manual_workflows") or wfa.get("repetitive_processes")
        ),
        "at_least_one_bottleneck": len(bns) >= 1,
        "ai_opportunity_or_no_opportunity_rationale": bool(
            opps or rde.get("not_applicable_rationale")
        ),
        "recommended_de_or_not_applicable": bool(
            rde.get("digital_employee_name") or rde.get("not_applicable")
        ),
        "roi_estimate_or_na": bool(
            roi.get("time_saved_description")
            or roi.get("cost_reduction_description")
            or roi.get("efficiency_gain_description")
            or roi.get("revenue_opportunity_description")
            or roi.get("not_applicable")
        ),
        "executive_summary_provided": bool(report.get("executive_summary", "").strip()),
        "personalized_outreach_provided": bool(
            report.get("personalized_outreach_insights", "").strip()
        ),
    }

    passed = sum(1 for v in results.values() if v)
    if passed == 10:
        status: CompletionStatus = "complete"
    elif passed >= 7:
        status = "needs_validation"
    else:
        status = "rework_required"

    return status, results


class _SafeEncoder(json.JSONEncoder):
    def default(self, obj):
        import decimal, uuid
        if isinstance(obj, decimal.Decimal):
            return float(obj)
        if isinstance(obj, (uuid.UUID,)):
            return str(obj)
        if hasattr(obj, "isoformat"):
            return obj.isoformat()
        return super().default(obj)


def _persist_report(
    report_id: str,
    assignment_id: str,
    qualified_company_id: str,
    business_profile_id: str,
    decision_maker_ids: list[str],
    bottleneck_ids: list[str],
    opportunity_ids: list[str],
    roi_estimate_ids: list[str],
    executive_summary: str,
    personalized_outreach_insights: str,
    no_opportunity_rationale: str | None,
    completion_status: str,
    overall_confidence_score: float,
    report: dict,
    markdown: str,
) -> str:
    """Insert the final report into business_discovery_reports, return report_id."""
    import json as _json

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO business_discovery_reports (
                    id, assignment_id, qualified_company_id, business_profile_id,
                    decision_maker_profile_ids, bottleneck_ids, opportunity_ids, roi_estimate_ids,
                    executive_summary, personalized_outreach_insights,
                    completion_status, overall_confidence_score,
                    no_opportunity_rationale, report_data, markdown_content
                ) VALUES (
                    %s, %s, %s, %s,
                    %s::uuid[], %s::uuid[], %s::uuid[], %s::uuid[],
                    %s, %s,
                    %s::completion_status, %s,
                    %s, %s::jsonb, %s
                )
                ON CONFLICT (id) DO UPDATE SET
                    completion_status          = EXCLUDED.completion_status,
                    overall_confidence_score   = EXCLUDED.overall_confidence_score,
                    report_data                = EXCLUDED.report_data,
                    markdown_content           = EXCLUDED.markdown_content;
                """,
                (
                    report_id,
                    assignment_id,
                    qualified_company_id,
                    business_profile_id,
                    decision_maker_ids,
                    bottleneck_ids,
                    opportunity_ids,
                    roi_estimate_ids,
                    executive_summary,
                    personalized_outreach_insights,
                    completion_status,
                    overall_confidence_score,
                    no_opportunity_rationale,
                    _json.dumps(report, cls=_SafeEncoder),
                    markdown,
                ),
            )
    return report_id


def _existing_report_id(assignment_id: str, company_id: str) -> str | None:
    """Return the ID of an existing report for this assignment+company pair, or None."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM business_discovery_reports WHERE assignment_id=%s AND qualified_company_id=%s LIMIT 1;",
                (assignment_id, company_id),
            )
            row = cur.fetchone()
    return str(row[0]) if row else None


def compile_report(
    assignment_id: str,
    company_id: str,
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
    persist: bool = True,
) -> dict[str, Any]:
    """Stage 10 entry point — compile, validate DoC, render, and optionally persist.

    Returns:
        {
            "report_id": str,
            "completion_status": "complete" | "needs_validation" | "incomplete",
            "doc_results": {criterion: bool, ...},
            "passed_count": int,
            "report": dict,          # full structured report
            "markdown": str,         # rendered Markdown
        }
    """
    company_name = qualified_company.get("company_name", "")
    log.info("Stage 10: entry", extra={"assignment_id": assignment_id, "stage": "reporting", "company": company_name})

    # Guard: skip if a report already exists for this company+assignment (prevents duplicates on restart)
    if persist:
        existing_id = _existing_report_id(assignment_id, company_id)
        if existing_id:
            log.info(
                "Stage 10: report already exists — skipping duplicate",
                extra={"assignment_id": assignment_id, "company": company_name, "existing_report_id": existing_id},
            )
            return {
                "report_id": existing_id,
                "completion_status": "complete",
                "doc_results": {},
                "passed_count": 10,
                "report": {},
                "markdown": "",
            }

    report_id = str(uuid.uuid4())

    # --- Assemble report ---
    report = build_report(
        report_id=report_id,
        assignment_id=assignment_id,
        qualified_company=qualified_company,
        business_profile=business_profile,
        decision_maker_ids=decision_maker_ids,
        bottleneck_ids=bottleneck_ids,
        opportunity_ids=opportunity_ids,
        roi_estimate_ids=roi_estimate_ids,
        executive_summary=executive_summary,
        personalized_outreach_insights=personalized_outreach_insights,
        workflow_analysis=workflow_analysis,
        no_opportunity_rationale=no_opportunity_rationale,
    )

    # --- DoC gate check ---
    completion_status, doc_results = _check_doc(report)
    report["completion_status"] = completion_status

    passed_count = sum(1 for v in doc_results.values() if v)
    failed_criteria = [k for k, v in doc_results.items() if not v]

    log.info(
        "Stage 10 DoC check",
        extra={
            "assignment_id": assignment_id,
            "stage": "reporting",
            "completion_status": completion_status,
            "passed": passed_count,
            "failed": failed_criteria,
        },
    )

    # --- Render Markdown ---
    markdown = render_report(report)

    # --- Persist ---
    if persist:
        _persist_report(
            report_id=report_id,
            assignment_id=assignment_id,
            qualified_company_id=company_id,
            business_profile_id=str(business_profile.get("id", "")),
            decision_maker_ids=decision_maker_ids,
            bottleneck_ids=bottleneck_ids,
            opportunity_ids=opportunity_ids,
            roi_estimate_ids=roi_estimate_ids,
            executive_summary=executive_summary,
            personalized_outreach_insights=personalized_outreach_insights,
            no_opportunity_rationale=no_opportunity_rationale,
            completion_status=completion_status,
            overall_confidence_score=float(report.get("overall_confidence_score", 0.0)),
            report=report,
            markdown=markdown,
        )
        log.info(
            "Report persisted",
            extra={"assignment_id": assignment_id, "report_id": report_id},
        )

    return {
        "report_id": report_id,
        "completion_status": completion_status,
        "doc_results": doc_results,
        "passed_count": passed_count,
        "report": report,
        "markdown": markdown,
    }
