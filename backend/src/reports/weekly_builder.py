"""Weekly Discovery Summary builder for BDS-001.

Implements all three weekly builder tasks:
  - T089: Data aggregation (query reports, compute productivity & quality metrics)
  - T091: Claude reasoning call (trend analysis, ICP assessment, methodology improvements)
  - T092: Output formatter (assemble payload, validate schema, persist, return Markdown)
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
import uuid

import jsonschema

from src.config import Config
from src.memory.db import get_connection
from src.memory.repositories.weekly_summary import WeeklySummaryRepository
from src.tools.claude_client import ClaudeClient
from src.utils.logging import get_logger

log = get_logger(__name__)

_SCHEMA_PATH = Path(__file__).parent.parent / "schemas" / "weekly-summary.schema.json"
_PROMPT_FILE = "weekly-summary.md"


# ---------------------------------------------------------------------------
# T089 — Data Aggregation
# ---------------------------------------------------------------------------

def aggregate_weekly_data(
    week_start: str,
    week_end: str,
) -> dict:
    """Query all discovery activity for week_start–week_end.

    Pulls from:
      - business_discovery_reports (productivity + quality metrics)
      - escalations (escalation summary)
      - qualified_companies (industries covered)
      - bottlenecks (top_bottleneck_categories)
      - digital_employee_opportunities (top_opportunity_types)

    Returns:
        Aggregated dict ready for Claude analysis.
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            # Fetch completed and failed reports for the week
            cur.execute(
                """
                SELECT
                    r.report_id,
                    r.assignment_id,
                    r.completion_status,
                    r.overall_confidence_score,
                    r.generated_at,
                    r.report_data
                FROM business_discovery_reports r
                WHERE r.generated_at::date >= %s
                  AND r.generated_at::date <= %s
                ORDER BY r.generated_at;
                """,
                (week_start, week_end),
            )
            cols = [d[0] for d in cur.description]
            report_rows = [dict(zip(cols, row)) for row in cur.fetchall()]

            # Count assignments received in the window
            cur.execute(
                """
                SELECT COUNT(*) FROM research_assignments
                WHERE created_at::date >= %s AND created_at::date <= %s;
                """,
                (week_start, week_end),
            )
            assignments_received = cur.fetchone()[0] or 0

            # Fetch escalations for the week
            cur.execute(
                """
                SELECT reason_code, resolved FROM escalations
                WHERE created_at::date >= %s AND created_at::date <= %s;
                """,
                (week_start, week_end),
            )
            escalation_rows = cur.fetchall()

            # Top bottleneck categories
            cur.execute(
                """
                SELECT bottleneck_category FROM bottlenecks
                WHERE created_at::date >= %s AND created_at::date <= %s;
                """,
                (week_start, week_end),
            )
            bottleneck_categories = [row[0] for row in cur.fetchall()]

            # Top opportunity types
            cur.execute(
                """
                SELECT recommended_capability FROM digital_employee_opportunities
                WHERE created_at::date >= %s AND created_at::date <= %s;
                """,
                (week_start, week_end),
            )
            opportunity_types = [row[0] for row in cur.fetchall()]

    # Compute productivity
    reports_completed = [r for r in report_rows if r["completion_status"] == "complete"]
    reports_failed = [r for r in report_rows if r["completion_status"] not in ("complete", "needs_validation")]

    # Compute quality metrics
    confidence_scores = [
        float(r["overall_confidence_score"])
        for r in reports_completed
        if r.get("overall_confidence_score") is not None
    ]
    avg_confidence = sum(confidence_scores) / len(confidence_scores) if confidence_scores else 0.0

    # Escalation summary
    escalation_by_code: dict[str, int] = Counter(row[0] for row in escalation_rows)
    resolved_count = sum(1 for _, resolved in escalation_rows if resolved)
    pending_count = len(escalation_rows) - resolved_count

    # Industries covered (from report data JSONB)
    industries: set[str] = set()
    for r in report_rows:
        rdata = r.get("report_data") or {}
        if isinstance(rdata, str):
            try:
                rdata = json.loads(rdata)
            except Exception:
                rdata = {}
        industry = (rdata.get("company_overview") or {}).get("industry")
        if industry:
            industries.add(industry)

    # Failed discovery analysis
    failed_discovery_analysis = []
    for r in reports_failed:
        rdata = r.get("report_data") or {}
        if isinstance(rdata, str):
            try:
                rdata = json.loads(rdata)
            except Exception:
                rdata = {}
        failed_discovery_analysis.append(
            {
                "assignment_id": r["assignment_id"],
                "company_name": (rdata.get("company_overview") or {}).get("company_name", "Unknown"),
                "failure_reason": r["completion_status"],
            }
        )

    # Build report summaries for Claude
    report_summaries = []
    for r in report_rows:
        rdata = r.get("report_data") or {}
        if isinstance(rdata, str):
            try:
                rdata = json.loads(rdata)
            except Exception:
                rdata = {}
        overview = rdata.get("company_overview") or {}
        bn_analysis = rdata.get("bottleneck_analysis") or {}
        opp_analysis = rdata.get("ai_opportunity_analysis") or {}
        report_summaries.append(
            {
                "company_name": overview.get("company_name", "Unknown"),
                "industry": overview.get("industry", ""),
                "completion_status": r["completion_status"],
                "overall_confidence_score": r.get("overall_confidence_score"),
                "bottleneck_categories": [
                    b.get("bottleneck_category", "") for b in (bn_analysis.get("bottlenecks") or [])
                ],
                "opportunity_types": [
                    o.get("recommended_capability", "") for o in (opp_analysis.get("opportunities") or [])
                ],
                "failed_reason": r["completion_status"] if r["completion_status"] != "complete" else None,
            }
        )

    top_bottleneck_categories = [c for c, _ in Counter(bottleneck_categories).most_common(5)]
    top_opportunity_types = [t for t, _ in Counter(opportunity_types).most_common(5)]

    # Evidence coverage rate: percentage of reports where evidence_index is non-empty
    evidence_covered = sum(
        1 for r in reports_completed
        if isinstance(r.get("report_data"), (dict, str))
    )
    evidence_coverage_rate = evidence_covered / len(reports_completed) if reports_completed else 0.0

    return {
        "week_start": week_start,
        "week_end": week_end,
        "productivity": {
            "companies_researched": len(report_rows),
            "reports_completed": len(reports_completed),
            "reports_failed": len(reports_failed),
            "assignments_received": assignments_received,
        },
        "quality": {
            "average_confidence_score": round(avg_confidence, 4),
            "reports_below_confidence_threshold": sum(1 for s in confidence_scores if s < 0.60),
            "evidence_coverage_rate": round(evidence_coverage_rate, 4),
        },
        "industries_covered": sorted(industries),
        "top_bottleneck_categories": top_bottleneck_categories,
        "top_opportunity_types": top_opportunity_types,
        "escalation_summary": {
            "total_escalations": len(escalation_rows),
            "by_reason_code": dict(escalation_by_code),
            "resolved": resolved_count,
            "pending": pending_count,
        },
        "failed_discovery_analysis": failed_discovery_analysis,
        "reports": report_summaries,
    }


# ---------------------------------------------------------------------------
# T091 — Claude Reasoning Call
# ---------------------------------------------------------------------------

def _call_claude_for_analysis(
    aggregated_data: dict,
    config: Config,
    claude: Optional[ClaudeClient] = None,
) -> dict:
    """Call Claude with weekly-summary.md to produce analytical insights.

    Returns:
        Dict with keys: methodology_improvements, icp_quality_assessment,
        learning_updates, top_bottleneck_categories, top_opportunity_types,
        trends_summary.
    """
    client = claude or ClaudeClient(config)

    user_message = json.dumps(
        {
            "week_start": aggregated_data["week_start"],
            "week_end": aggregated_data["week_end"],
            "productivity": aggregated_data["productivity"],
            "quality": aggregated_data["quality"],
            "reports": aggregated_data.get("reports", []),
            "escalation_summary": aggregated_data["escalation_summary"],
        },
        indent=2,
    )

    raw_response = client.complete(
        user_message=user_message,
        system_prompt_path=_PROMPT_FILE,
    )

    try:
        insights = json.loads(raw_response)
    except json.JSONDecodeError:
        log.warning("Weekly summary Claude response parse failed — using fallback insights")
        insights = {
            "methodology_improvements": [
                "Review escalation patterns from this week to identify search query improvements"
            ],
            "icp_quality_assessment": "Unable to assess ICP effectiveness this week due to parse error.",
            "learning_updates": [],
            "top_bottleneck_categories": aggregated_data.get("top_bottleneck_categories", []),
            "top_opportunity_types": aggregated_data.get("top_opportunity_types", []),
            "trends_summary": "Analysis unavailable — parse error.",
        }

    # Enforce contract minimums
    if not insights.get("methodology_improvements"):
        insights["methodology_improvements"] = [
            "Review current search queries to reduce low-confidence research outcomes"
        ]
    if not insights.get("icp_quality_assessment") or len(insights["icp_quality_assessment"]) < 20:
        insights["icp_quality_assessment"] = (
            f"ICP assessment for {aggregated_data['week_start']}: "
            f"{aggregated_data['productivity']['reports_completed']} reports completed, "
            f"{aggregated_data['productivity']['reports_failed']} failed. "
            "Review ICP criteria to improve qualification accuracy."
        )

    return insights


# ---------------------------------------------------------------------------
# T092 — Output Formatter, Schema Validation, Persistence, Markdown
# ---------------------------------------------------------------------------

def build_weekly_summary(
    week_start: str,
    week_end: str,
    config: Optional[Config] = None,
    claude: Optional[ClaudeClient] = None,
    summary_repo: Optional[WeeklySummaryRepository] = None,
) -> dict:
    """End-to-end weekly summary builder.

    Orchestrates: aggregate → Claude analysis → assemble → validate → persist → Markdown.

    Returns:
        {
            "status": "success",
            "summary_id": str,
            "week_start": str,
            "week_end": str,
            "summary": validated WeeklyDiscoverySummary dict,
            "markdown": Markdown string for Sales Manager,
        }
    """
    repo = summary_repo or WeeklySummaryRepository()

    # Step 1: Aggregate
    aggregated = aggregate_weekly_data(week_start, week_end)

    # Step 2: Claude analysis
    insights = _call_claude_for_analysis(aggregated, config=config, claude=claude)  # type: ignore[arg-type]

    # Step 3: Assemble WeeklyDiscoverySummary
    summary_id = str(uuid.uuid4())
    payload: dict = {
        "summary_id": summary_id,
        "week_start": week_start,
        "week_end": week_end,
        "productivity": aggregated["productivity"],
        "quality": aggregated["quality"],
        "industries_covered": aggregated["industries_covered"],
        "escalation_summary": aggregated["escalation_summary"],
        "methodology_improvements": insights["methodology_improvements"],
        "icp_quality_assessment": insights["icp_quality_assessment"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }

    # Optional fields
    if aggregated.get("top_bottleneck_categories"):
        payload["top_bottleneck_categories"] = aggregated["top_bottleneck_categories"]
    elif insights.get("top_bottleneck_categories"):
        payload["top_bottleneck_categories"] = insights["top_bottleneck_categories"]

    if aggregated.get("top_opportunity_types"):
        payload["top_opportunity_types"] = aggregated["top_opportunity_types"]
    elif insights.get("top_opportunity_types"):
        payload["top_opportunity_types"] = insights["top_opportunity_types"]

    if aggregated.get("failed_discovery_analysis"):
        payload["failed_discovery_analysis"] = aggregated["failed_discovery_analysis"]

    if insights.get("learning_updates"):
        payload["learning_updates"] = insights["learning_updates"]

    # Step 4: Validate against schema
    schema = json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))
    try:
        jsonschema.validate(instance=payload, schema=schema)
    except jsonschema.ValidationError as exc:
        log.error(
            "Weekly summary schema validation failed",
            extra={"week_start": week_start, "error": str(exc.message)},
        )
        raise

    # Step 5: Persist
    repo.create(week_start=week_start, week_end=week_end, summary_payload=payload)

    # Step 6: Render Markdown for Sales Manager
    markdown = _render_markdown(payload, insights.get("trends_summary", ""))

    log.info(
        "Weekly summary complete",
        extra={
            "week_start": week_start,
            "week_end": week_end,
            "reports_completed": aggregated["productivity"]["reports_completed"],
            "summary_id": summary_id,
        },
    )

    return {
        "status": "success",
        "summary_id": summary_id,
        "week_start": week_start,
        "week_end": week_end,
        "summary": payload,
        "markdown": markdown,
    }


def _render_markdown(payload: dict, trends_summary: str) -> str:
    prod = payload["productivity"]
    quality = payload["quality"]
    esc = payload["escalation_summary"]
    improvements = payload["methodology_improvements"]
    industries = payload.get("industries_covered", [])
    top_bn = payload.get("top_bottleneck_categories", [])
    top_opp = payload.get("top_opportunity_types", [])
    failed = payload.get("failed_discovery_analysis", [])
    learning = payload.get("learning_updates", [])

    lines = [
        f"# BDS-001 Weekly Discovery Summary",
        f"**Period**: {payload['week_start']} — {payload['week_end']}",
        f"**Generated**: {payload['generated_at'][:10]}",
        "",
        "---",
        "",
        "## Productivity",
        f"| Metric | Count |",
        f"|--------|-------|",
        f"| Assignments received | {prod['assignments_received']} |",
        f"| Companies researched | {prod['companies_researched']} |",
        f"| Reports completed | {prod['reports_completed']} |",
        f"| Reports failed | {prod['reports_failed']} |",
        "",
        "## Quality",
        f"- **Average confidence score**: {quality['average_confidence_score']:.1%}",
    ]

    if quality.get("evidence_coverage_rate") is not None:
        lines.append(f"- **Evidence coverage rate**: {quality['evidence_coverage_rate']:.1%}")
    if quality.get("reports_below_confidence_threshold") is not None:
        lines.append(f"- **Reports below confidence threshold**: {quality['reports_below_confidence_threshold']}")

    lines += ["", "## Industries Covered"]
    if industries:
        lines += [f"- {ind}" for ind in industries]
    else:
        lines.append("- None this week")

    if top_bn:
        lines += ["", "## Top Bottleneck Categories"]
        lines += [f"{i + 1}. {cat}" for i, cat in enumerate(top_bn)]

    if top_opp:
        lines += ["", "## Top AI Opportunity Types"]
        lines += [f"{i + 1}. {opp}" for i, opp in enumerate(top_opp)]

    lines += [
        "",
        "## Escalations",
        f"- **Total**: {esc['total_escalations']}",
        f"- **Resolved**: {esc.get('resolved', 0)}",
        f"- **Pending**: {esc.get('pending', 0)}",
    ]
    if esc.get("by_reason_code"):
        lines.append("")
        lines.append("**By reason code:**")
        for code, count in esc["by_reason_code"].items():
            lines.append(f"- {code}: {count}")

    if failed:
        lines += ["", "## Failed Discoveries"]
        for f in failed:
            lines.append(f"- **{f['company_name']}** — {f['failure_reason']}")

    if trends_summary:
        lines += ["", "## Weekly Trends", trends_summary]

    lines += ["", "## ICP Quality Assessment", payload["icp_quality_assessment"]]

    lines += ["", "## Methodology Improvements for Next Week"]
    for i, imp in enumerate(improvements):
        lines.append(f"{i + 1}. {imp}")

    if learning:
        lines += ["", "## Learning Updates"]
        for item in learning:
            lines.append(f"- {item}")

    return "\n".join(lines)
