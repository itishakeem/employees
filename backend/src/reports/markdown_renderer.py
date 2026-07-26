"""Markdown report renderer for BDS-001.

Converts a business-discovery-report-output.json dict into a structured
Markdown document covering all 8 Definition-of-Success question sections.
"""
from __future__ import annotations

from datetime import datetime


def render_report(report: dict) -> str:
    """Convert assembled report dict → formatted Markdown string."""
    lines: list[str] = []

    company_name = report.get("company_overview", {}).get("company_name", "Unknown Company")
    generated_at = report.get("generated_at", datetime.utcnow().isoformat())
    confidence = report.get("overall_confidence_score", 0.0)
    status = report.get("completion_status", "needs_validation")

    # --- Header ---
    lines += [
        f"# Business Discovery Report: {company_name}",
        "",
        f"**Generated**: {_fmt_date(generated_at)}  ",
        f"**Assignment**: {report.get('assignment_id', '')}  ",
        f"**Overall Confidence**: {_pct(confidence)}  ",
        f"**Status**: {status.replace('_', ' ').title()}",
        "",
        "---",
        "",
    ]

    # --- Executive Summary ---
    lines += [
        "## Executive Summary",
        "",
        report.get("executive_summary", "_Not available._"),
        "",
        "---",
        "",
    ]

    # --- Section 1: Company Overview (DoS Q1: What does the company do?) ---
    co = report.get("company_overview", {})
    lines += [
        "## 1. Company Overview",
        "_What does the company do?_",
        "",
        f"**Industry**: {co.get('industry', 'Unknown')}  ",
        f"**Domain**: {co.get('company_domain', '')}  ",
        f"**Growth Stage**: {co.get('growth_stage', '').replace('_', ' ').title()}  ",
        f"**Size**: {co.get('company_size_estimate', 'Unknown')}  ",
        f"**Confidence**: {_pct(co.get('confidence_score'))}",
        "",
        "**Products & Services**:",
        "",
    ]
    for item in co.get("products_services", []):
        lines.append(f"- {item}")
    lines += [
        "",
        f"**Revenue Model**: {co.get('revenue_model', 'Unknown')}",
        "",
        "**Customer Segments**:",
        "",
    ]
    for seg in co.get("customer_segments", []):
        lines.append(f"- {seg}")
    lines += ["", "---", ""]

    # --- Section 2: Business Operations (DoS Q2: How does it operate?) ---
    ops = report.get("business_operations", {})
    lines += [
        "## 2. Business Operations",
        "_How does the business operate?_",
        "",
        f"**Confidence**: {_pct(ops.get('confidence_score'))}",
        "",
        "**Workflow Summary**:",
        "",
        ops.get("workflow_summary", "_Not available._"),
        "",
        "**Customer Journey**:",
        "",
        ops.get("customer_journey_summary", "_Not available._"),
        "",
        "**Communication Methods**:",
        "",
    ]
    for method in ops.get("communication_methods", []):
        lines.append(f"- {method}")
    lines += ["", "**Administrative Processes**:", ""]
    for proc in ops.get("administrative_processes", []):
        lines.append(f"- {proc}")
    lines += ["", "---", ""]

    # --- Section 3: Decision Makers (DoS Q3: Who makes decisions?) ---
    dms = report.get("decision_makers", [])
    lines += [
        "## 3. Decision Makers",
        "_Who makes buying decisions?_",
        "",
    ]
    if dms:
        for dm in dms:
            lines += [
                f"### {dm.get('full_name', 'Unknown')}",
                f"**Role**: {dm.get('role', '')}  ",
                f"**Category**: {dm.get('role_category', '').replace('_', ' ').title()}  ",
                f"**Confidence**: {_pct(dm.get('confidence_score'))}  ",
                f"**Source**: {dm.get('source_url', '')}",
            ]
            if dm.get("linkedin_url"):
                lines.append(f"**LinkedIn**: {dm['linkedin_url']}")
            if dm.get("public_contact_info"):
                lines.append(f"**Contact**: {dm['public_contact_info']}")
            lines.append("")
    else:
        lines.append("_No decision makers identified. See escalation record for details._")
        lines.append("")
    lines += ["---", ""]

    # --- Section 4: Workflow Analysis (DoS Q4: What repetitive work exists?) ---
    wfa = report.get("workflow_analysis", {})
    lines += [
        "## 4. Workflow Analysis",
        "_What repetitive work exists?_",
        "",
        f"**Confidence**: {_pct(wfa.get('confidence_score'))}",
        "",
        "**Manual Workflows Identified**:",
        "",
    ]
    for wf in wfa.get("manual_workflows", []):
        lines.append(f"- {wf}")
    lines += ["", "**Repetitive Processes**:", ""]
    for rp in wfa.get("repetitive_processes", []):
        lines.append(f"- {rp}")
    lines += ["", "---", ""]

    # --- Section 5: Bottleneck Analysis (DoS Q5: What bottlenecks exist?) ---
    bns = report.get("bottleneck_analysis", [])
    lines += [
        "## 5. Bottleneck Analysis",
        "_What is slowing the business down?_",
        "",
    ]
    if bns:
        for i, bn in enumerate(bns, 1):
            severity = bn.get("severity", "medium").upper()
            lines += [
                f"### Bottleneck {i}: {bn.get('description', '')}",
                f"**Category**: {bn.get('bottleneck_category', '').replace('_', ' ').title()}  ",
                f"**Severity**: {severity}  ",
                f"**Confidence**: {_pct(bn.get('confidence_score'))}",
                "",
                f"**Business Impact**: {bn.get('business_impact', '')}",
                "",
                "**Evidence**:",
                "",
            ]
            for ev in bn.get("evidence", []):
                lines.append(f"- [{ev.get('title', ev.get('url', ''))}]({ev.get('url', '')})")
            lines.append("")
    else:
        lines.append("_No bottlenecks identified._")
        lines.append("")
    lines += ["---", ""]

    # --- Section 6: AI Opportunity Analysis (DoS Q6: Where can AI create value?) ---
    opps = report.get("ai_opportunity_analysis", [])
    lines += [
        "## 6. AI Opportunity Analysis",
        "_Where can Digital Employees create measurable value?_",
        "",
    ]
    if opps:
        for i, opp in enumerate(opps, 1):
            lines += [
                f"### Opportunity {i}",
                f"**Linked to**: {opp.get('bottleneck_reference', '')}  ",
                f"**Capability**: {opp.get('recommended_capability', '')}  ",
                f"**Priority**: {opp.get('priority', 'medium').title()}  ",
                f"**Confidence**: {_pct(opp.get('confidence_score'))}",
                "",
                "**Value Dimensions**:",
                "",
            ]
            for vd in opp.get("value_dimensions", []):
                lines.append(f"- {vd.replace('_', ' ').title()}")
            lines += [
                "",
                f"**Expected Outcome**: {opp.get('expected_business_outcome', '')}",
                "",
            ]
    else:
        lines.append("_No AI opportunity identified for this company at this time._")
        lines.append("")
    lines += ["---", ""]

    # --- Section 7: Recommended Digital Employee (DoS Q7: Which DE?) ---
    rde = report.get("recommended_digital_employee", {})
    lines += [
        "## 7. Recommended Digital Employee",
        "_Which TechNova Digital Employee should be recommended, and why?_",
        "",
    ]
    if rde.get("not_applicable"):
        lines += [
            "**No recommendation at this time.**",
            "",
            f"**Rationale**: {rde.get('not_applicable_rationale', '')}",
        ]
    else:
        lines += [
            f"**Digital Employee**: {rde.get('digital_employee_name', '')}  ",
            f"**Capability**: {rde.get('recommended_capability', '')}  ",
            f"**Confidence**: {_pct(rde.get('confidence_score'))}",
            "",
            f"**Justification**: {rde.get('justification', '')}",
        ]
    lines += ["", "---", ""]

    # --- Section 8: ROI Estimate (DoS Q8: What is the expected value?) ---
    roi = report.get("roi_estimate", {})
    lines += [
        "## 8. ROI Estimate",
        "_What is the expected business value?_",
        "",
        f"**Confidence**: {_pct(roi.get('confidence_score'))}",
        "",
    ]
    for field, label in [
        ("time_saved_description", "Time Savings"),
        ("cost_reduction_description", "Cost Reduction"),
        ("efficiency_gain_description", "Efficiency Gain"),
        ("revenue_opportunity_description", "Revenue Opportunity"),
    ]:
        if roi.get(field):
            lines += [f"**{label}**: {roi[field]}", ""]

    lines += ["**Assumptions**:", ""]
    for assumption in roi.get("assumptions", []):
        lines.append(f"- _{assumption}_")
    lines += ["", "---", ""]

    # --- Section 9: Personalised Outreach Insights ---
    lines += [
        "## 9. Personalised Outreach Insights",
        "",
        report.get("personalized_outreach_insights", "_Not available._"),
        "",
        "---",
        "",
    ]

    # --- Section 10: Evidence Index ---
    evidence = report.get("evidence_index", [])
    lines += [
        "## 10. Evidence Index",
        f"_{len(evidence)} source(s) cited in this report._",
        "",
    ]
    for ev in evidence:
        title = ev.get("title") or ev.get("url", "Unknown")
        url = ev.get("url", "")
        recency = ev.get("recency_months", "?")
        stype = ev.get("source_type", "other")
        lines.append(
            f"- [{title}]({url}) — {stype.replace('_', ' ').title()}, {recency} months old"
        )
    lines += ["", "---", ""]

    # --- Footer ---
    lines += [
        f"_Generated by BDS-001 Business Discovery Specialist · {_fmt_date(generated_at)}_",
        f"_Report ID: {report.get('report_id', '')}_",
    ]

    return "\n".join(lines)


def _pct(score) -> str:
    if score is None:
        return "N/A"
    return f"{int(float(score) * 100)}%"


def _fmt_date(iso: str) -> str:
    try:
        dt = datetime.fromisoformat(iso.rstrip("Z"))
        return dt.strftime("%d %B %Y %H:%M UTC")
    except Exception:
        return iso
