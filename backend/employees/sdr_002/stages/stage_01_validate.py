"""Stage 1 — BDR Fetch and Structural Validation.

Fetches the Business Discovery Report and all related entities from the DB.
Raises BDRValidationError if any required section is absent.
"""
from __future__ import annotations

import uuid
from typing import Any

from src.config import Config
from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)


class BDRValidationError(Exception):
    """Raised when the BDR fails structural validation."""


def _fetch_row(conn, table: str, record_id: str) -> dict[str, Any] | None:
    with conn.cursor() as cur:
        cur.execute(f"SELECT * FROM {table} WHERE id = %s::uuid;", (record_id,))
        row = cur.fetchone()
        if row is None:
            return None
        cols = [d[0] for d in cur.description]
        return dict(zip(cols, row))


def _parse_pg_array(value) -> list[str]:
    """Parse a PostgreSQL uuid[] value into a list of UUID strings.

    psycopg2 returns uuid[] columns as raw array literals e.g. '{uuid1,uuid2}'
    rather than deserialising them automatically.
    """
    if not value:
        return []
    if isinstance(value, list):
        return [str(x) for x in value]
    if isinstance(value, str) and value.startswith("{"):
        return [x.strip() for x in value.strip("{}").split(",") if x.strip()]
    return []


def _fetch_rows(conn, table: str, ids: list[str]) -> list[dict[str, Any]]:
    if not ids:
        return []
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT * FROM {table} WHERE id = ANY(%s::uuid[]);",
            (ids,),
        )
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]


def validate_bdr(bdr_report_id: uuid.UUID, config: Config) -> dict[str, Any]:
    """Fetch BDR and related entities; return a structured dict.

    Returned keys: bdr, company, business_profile, decision_makers,
                   bottlenecks, opportunities, roi_estimates
    """
    report_id_str = str(bdr_report_id)

    with get_connection() as conn:
        bdr = _fetch_row(conn, "business_discovery_reports", report_id_str)
        if bdr is None:
            raise BDRValidationError(f"BDR not found: {bdr_report_id}")

        company = _fetch_row(conn, "qualified_companies", str(bdr["qualified_company_id"]))
        if company is None:
            raise BDRValidationError("BDR references a missing qualified_company record.")

        business_profile = _fetch_row(conn, "business_profiles", str(bdr["business_profile_id"]))
        if business_profile is None:
            raise BDRValidationError("BDR references a missing business_profile record.")

        dm_ids = _parse_pg_array(bdr.get("decision_maker_profile_ids"))
        decision_makers = _fetch_rows(conn, "decision_maker_profiles", dm_ids)

        bottleneck_ids = _parse_pg_array(bdr.get("bottleneck_ids"))
        bottlenecks = _fetch_rows(conn, "bottlenecks", bottleneck_ids)

        opp_ids = _parse_pg_array(bdr.get("opportunity_ids"))
        opportunities = _fetch_rows(conn, "digital_employee_opportunities", opp_ids)

        roi_ids = _parse_pg_array(bdr.get("roi_estimate_ids"))
        roi_estimates = _fetch_rows(conn, "roi_estimates", roi_ids)

    # Structural validation
    missing: list[str] = []
    if not company.get("company_name"):
        missing.append("Company Information (company_name)")
    if not company.get("industry"):
        missing.append("Business Profile (industry)")
    if not bottlenecks:
        missing.append("Business Bottlenecks")
    if not opportunities:
        missing.append("AI Opportunities")
    if bdr.get("overall_confidence_score") is None:
        missing.append("Confidence Score")

    if missing:
        raise BDRValidationError(
            f"BDR {bdr_report_id} is missing required sections: {', '.join(missing)}"
        )

    log.info(
        "Stage 1: BDR validated",
        extra={
            "bdr_report_id": report_id_str,
            "company": company["company_name"],
            "bottlenecks": len(bottlenecks),
            "decision_makers": len(decision_makers),
            "confidence": float(bdr["overall_confidence_score"]),
        },
    )

    return {
        "bdr": bdr,
        "company": company,
        "business_profile": business_profile,
        "decision_makers": decision_makers,
        "bottlenecks": bottlenecks,
        "opportunities": opportunities,
        "roi_estimates": roi_estimates,
    }
