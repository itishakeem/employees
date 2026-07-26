"""Analytics endpoints.

GET /api/analytics/kpis — all dashboard KPIs computed from the database
"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from api.deps import get_current_user
from api.models.shared import wrap_response
from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/api/analytics", tags=["analytics"])


def _safe_count(cur, sql: str, params: tuple = ()) -> int:
    try:
        cur.execute(sql, params)
        row = cur.fetchone()
        return int(row[0]) if row and row[0] is not None else 0
    except Exception:
        return 0


def _safe_float(cur, sql: str, params: tuple = ()) -> float | None:
    try:
        cur.execute(sql, params)
        row = cur.fetchone()
        return float(row[0]) if row and row[0] is not None else None
    except Exception:
        return None


@router.get("/kpis")
def get_kpis(_user: dict = Depends(get_current_user)):
    """Return all dashboard KPIs computed from the PostgreSQL database."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            reports_generated = _safe_count(cur, "SELECT COUNT(*) FROM business_discovery_reports;")
            avg_confidence = _safe_float(cur, "SELECT AVG(overall_confidence_score) FROM business_discovery_reports;")
            avg_completion_seconds = _safe_float(cur, """
                SELECT AVG(EXTRACT(EPOCH FROM (completed_at - created_at)))
                FROM research_assignments
                WHERE status = 'complete' AND completed_at IS NOT NULL;
            """)
            avg_completion_minutes = round(avg_completion_seconds / 60, 1) if avg_completion_seconds else None

            total_assignments = _safe_count(cur, "SELECT COUNT(*) FROM research_assignments;")
            escalated_assignments = _safe_count(cur,
                "SELECT COUNT(DISTINCT assignment_id) FROM escalation_records;"
            )
            escalation_rate = round(escalated_assignments / total_assignments, 3) if total_assignments else 0.0

            industries_processed = _safe_count(
                cur, "SELECT COUNT(DISTINCT target_industry) FROM research_assignments;"
            )
            opportunities_found = _safe_count(
                cur, "SELECT COUNT(*) FROM digital_employee_opportunities;"
            )

            active_employees = _safe_count(
                cur, "SELECT COUNT(*) FROM digital_employees WHERE status = 'active';"
            )
            active_assignments = _safe_count(
                cur, "SELECT COUNT(*) FROM research_assignments WHERE status = 'in_progress';"
            )
            companies_discovered = _safe_count(
                cur, "SELECT COUNT(*) FROM qualified_companies;"
            )
            open_escalations = _safe_count(
                cur, "SELECT COUNT(*) FROM escalation_records WHERE resolved_at IS NULL;"
            )
            total_campaigns = _safe_count(
                cur, "SELECT COUNT(*) FROM outreach_campaigns;"
            )
            pending_approval = _safe_count(
                cur, "SELECT COUNT(*) FROM outreach_campaigns WHERE status = 'pending_approval';"
            )

    return wrap_response({
        "reports_generated": reports_generated,
        "avg_confidence": round(avg_confidence, 3) if avg_confidence is not None else None,
        "avg_completion_time_minutes": avg_completion_minutes,
        "escalation_rate": escalation_rate,
        "industries_processed": industries_processed,
        "opportunities_found": opportunities_found,
        "active_employees": active_employees,
        "active_assignments": active_assignments,
        "companies_discovered": companies_discovered,
        "open_escalations": open_escalations,
        "total_campaigns": total_campaigns,
        "pending_approval": pending_approval,
    })
