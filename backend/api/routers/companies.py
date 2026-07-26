"""Company endpoints.

GET /api/companies           — list with search/filter/sort/paginate
GET /api/companies/{id}      — full business intelligence
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status

from api.deps import get_current_user
from api.models.shared import wrap_response
from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/api/companies", tags=["companies"])


def _row_to_dict(row, cols) -> dict:
    d = dict(zip(cols, row))
    for k, v in d.items():
        if hasattr(v, '__str__') and str(type(v)) == "<class 'uuid.UUID'>":
            d[k] = str(v)
    return d


def _stringify(d: dict) -> dict:
    """Convert UUID values to strings for JSON serialisation."""
    result = {}
    for k, v in d.items():
        if v is not None and hasattr(v, 'hex'):  # UUID check
            result[k] = str(v)
        else:
            result[k] = v
    return result


@router.get("")
def list_companies(
    q: Optional[str] = None,
    qualification_status: Optional[str] = None,
    priority: Optional[str] = None,
    sort: str = "qualified_at",    # qualified_at | priority_score | confidence
    page: int = 1,
    limit: int = 20,
    _user: dict = Depends(get_current_user),
):
    """List discovered companies with optional search, filter, and sort."""
    offset = (page - 1) * limit
    params: list = []
    where_clauses: list[str] = []

    if q:
        where_clauses.append("(qc.company_name ILIKE %s OR qc.industry ILIKE %s)")
        params += [f"%{q}%", f"%{q}%"]

    if qualification_status:
        where_clauses.append("qc.priority_score IS NOT NULL")  # placeholder; real status in candidate store

    # sort column whitelist
    sort_col = {
        "qualified_at": "qc.qualified_at",
        "priority_score": "qc.priority_score",
        "confidence": "COALESCE(bdr.overall_confidence_score, 0)",
    }.get(sort, "qc.qualified_at")

    where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
    params += [limit, offset]

    sql = f"""
        SELECT
            qc.id, qc.company_name, qc.industry, qc.geographic_region,
            qc.company_domain, qc.priority_score, qc.legitimacy_verified,
            qc.qualified_at, qc.assignment_id,
            bdr.overall_confidence_score, bdr.completion_status
        FROM qualified_companies qc
        LEFT JOIN LATERAL (
            SELECT overall_confidence_score, completion_status
            FROM business_discovery_reports
            WHERE qualified_company_id = qc.id
            ORDER BY created_at DESC
            LIMIT 1
        ) bdr ON true
        {where_sql}
        ORDER BY {sort_col} DESC
        LIMIT %s OFFSET %s;
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            cols = [d[0] for d in cur.description]
            rows = [_stringify(_row_to_dict(r, cols)) for r in cur.fetchall()]

    return wrap_response(rows, meta={"page": page, "limit": limit, "sort": sort})


@router.get("/{company_id}")
def get_company(company_id: str, _user: dict = Depends(get_current_user)):
    """Return full business intelligence for a company."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            # Base company record
            cur.execute("SELECT * FROM qualified_companies WHERE id = %s;", (company_id,))
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found")
            cols = [d[0] for d in cur.description]
            company = _stringify(_row_to_dict(row, cols))

            # Business profile
            cur.execute(
                "SELECT * FROM business_profiles WHERE qualified_company_id = %s LIMIT 1;",
                (company_id,),
            )
            row = cur.fetchone()
            profile = None
            if row:
                cols = [d[0] for d in cur.description]
                profile = _stringify(_row_to_dict(row, cols))

            # Decision makers
            cur.execute(
                "SELECT * FROM decision_maker_profiles WHERE qualified_company_id = %s;",
                (company_id,),
            )
            cols = [d[0] for d in cur.description]
            decision_makers = [_stringify(_row_to_dict(r, cols)) for r in cur.fetchall()]

            # Bottlenecks
            cur.execute(
                "SELECT * FROM bottlenecks WHERE qualified_company_id = %s;",
                (company_id,),
            )
            cols = [d[0] for d in cur.description]
            bottlenecks = [_stringify(_row_to_dict(r, cols)) for r in cur.fetchall()]

            # Opportunities
            cur.execute(
                "SELECT * FROM digital_employee_opportunities WHERE qualified_company_id = %s;",
                (company_id,),
            )
            cols = [d[0] for d in cur.description]
            opportunities = [_stringify(_row_to_dict(r, cols)) for r in cur.fetchall()]

            # ROI estimates
            cur.execute(
                "SELECT * FROM roi_estimates WHERE qualified_company_id = %s;",
                (company_id,),
            )
            cols = [d[0] for d in cur.description]
            roi_estimates = [_stringify(_row_to_dict(r, cols)) for r in cur.fetchall()]

            # Business discovery report
            cur.execute(
                "SELECT * FROM business_discovery_reports WHERE qualified_company_id = %s ORDER BY created_at DESC LIMIT 1;",
                (company_id,),
            )
            row = cur.fetchone()
            report = None
            if row:
                cols = [d[0] for d in cur.description]
                report = _stringify(_row_to_dict(row, cols))

    return wrap_response({
        "company": company,
        "business_profile": profile,
        "decision_makers": decision_makers,
        "bottlenecks": bottlenecks,
        "opportunities": opportunities,
        "roi_estimates": roi_estimates,
        "report": report,
    })
