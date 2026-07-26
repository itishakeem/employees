"""Employee registry endpoints.

GET /api/employees          — list all Digital Employees
GET /api/employees/{id}     — single employee + memory layer counts + last 5 reports
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from api.deps import get_current_user
from api.models.shared import wrap_response
from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/api/employees", tags=["employees"])


def _row_to_dict(row, cols) -> dict:
    return dict(zip(cols, row))


def _fetch_employees() -> list[dict]:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    de.id, de.name, de.mission, de.status,
                    de.current_assignment_id, de.current_stage,
                    de.confidence_last_run, de.reports_generated,
                    de.responsibilities,
                    ra.target_industry, ra.geographic_region,
                    COALESCE(oc.campaign_count, 0) AS campaigns_generated
                FROM digital_employees de
                LEFT JOIN research_assignments ra ON ra.id = de.current_assignment_id
                LEFT JOIN (
                    SELECT COUNT(*) AS campaign_count FROM outreach_campaigns
                ) oc ON de.id = 'sdr-002'
                ORDER BY de.id;
            """)
            cols = [d[0] for d in cur.description]
            return [_row_to_dict(r, cols) for r in cur.fetchall()]


def _fetch_employee(employee_id: str) -> dict | None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM digital_employees WHERE id = %s;", (employee_id,))
            row = cur.fetchone()
            if not row:
                return None
            cols = [d[0] for d in cur.description]
            return _row_to_dict(row, cols)


def _fetch_memory_counts() -> dict:
    """Return record counts per memory layer."""
    counts = {}
    with get_connection() as conn:
        with conn.cursor() as cur:
            for table, label in [
                ("digital_employee_library", "longterm"),
                ("qualified_companies", "episodic"),
                ("business_terminology", "semantic"),
            ]:
                try:
                    cur.execute(f"SELECT COUNT(*) FROM {table};")
                    counts[label] = cur.fetchone()[0]
                except Exception:
                    counts[label] = 0
    counts["working"] = 0  # working memory is in-process; no persistent count
    return counts


def _fetch_recent_reports(employee_id: str, limit: int = 5) -> list[dict]:
    """Return the last `limit` Business Discovery Reports across all assignments."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    bdr.id, bdr.created_at, bdr.completion_status,
                    bdr.overall_confidence_score, qc.company_name
                FROM business_discovery_reports bdr
                JOIN qualified_companies qc ON qc.id = bdr.qualified_company_id
                ORDER BY bdr.created_at DESC
                LIMIT %s;
            """, (limit,))
            cols = [d[0] for d in cur.description]
            return [_row_to_dict(r, cols) for r in cur.fetchall()]


@router.get("")
def list_employees(_user: dict = Depends(get_current_user)):
    employees = _fetch_employees()
    # Serialize UUIDs and arrays
    for emp in employees:
        emp["id"] = str(emp["id"])
        if emp.get("current_assignment_id"):
            emp["current_assignment_id"] = str(emp["current_assignment_id"])
        if emp.get("responsibilities") and not isinstance(emp["responsibilities"], list):
            emp["responsibilities"] = list(emp["responsibilities"])
    return wrap_response(employees)


@router.get("/{employee_id}")
def get_employee(employee_id: str, _user: dict = Depends(get_current_user)):
    emp = _fetch_employee(employee_id)
    if not emp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")

    emp["id"] = str(emp["id"])
    if emp.get("current_assignment_id"):
        emp["current_assignment_id"] = str(emp["current_assignment_id"])
    if emp.get("responsibilities") and not isinstance(emp["responsibilities"], list):
        emp["responsibilities"] = list(emp["responsibilities"])

    memory_counts = _fetch_memory_counts()
    recent_reports = _fetch_recent_reports(employee_id, limit=5)
    for r in recent_reports:
        r["id"] = str(r["id"])

    return wrap_response({
        **emp,
        "memory_summary": memory_counts,
        "recent_reports": recent_reports,
    })
