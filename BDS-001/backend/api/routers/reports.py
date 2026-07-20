"""Reports endpoints.

GET /api/reports               — list reports (paginated, filterable by company)
GET /api/reports/{id}          — full report JSON + markdown content
GET /api/reports/{id}/download — serve .md file as attachment
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response

from api.deps import get_current_user
from api.models.shared import wrap_response
from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/api/reports", tags=["reports"])


def _row_to_dict(row, cols) -> dict:
    d = dict(zip(cols, row))
    result = {}
    for k, v in d.items():
        result[k] = str(v) if (v is not None and hasattr(v, 'hex')) else v
    return result


def _fetch_report(report_id: str) -> dict | None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    bdr.*,
                    qc.company_name,
                    qc.industry,
                    qc.company_domain
                FROM business_discovery_reports bdr
                JOIN qualified_companies qc ON qc.id = bdr.qualified_company_id
                WHERE bdr.id = %s;
            """, (report_id,))
            row = cur.fetchone()
            if not row:
                return None
            cols = [d[0] for d in cur.description]
            return _row_to_dict(row, cols)


def _fetch_markdown(report_id: str) -> str | None:
    """Retrieve the stored Markdown content for the report."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            # Markdown is stored in the report_markdown column if it exists
            try:
                cur.execute(
                    "SELECT report_markdown FROM business_discovery_reports WHERE id = %s;",
                    (report_id,),
                )
                row = cur.fetchone()
                return row[0] if row else None
            except Exception:
                return None


@router.get("")
def list_reports(
    company: Optional[str] = None,
    page: int = 1,
    limit: int = 20,
    _user: dict = Depends(get_current_user),
):
    offset = (page - 1) * limit
    params: list = []
    where_clauses: list[str] = []

    if company:
        where_clauses.append("qc.company_name ILIKE %s")
        params.append(f"%{company}%")

    where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
    params += [limit, offset]

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                SELECT
                    bdr.id, bdr.created_at, bdr.completion_status,
                    bdr.overall_confidence_score,
                    qc.company_name, qc.industry
                FROM business_discovery_reports bdr
                JOIN qualified_companies qc ON qc.id = bdr.qualified_company_id
                {where_sql}
                ORDER BY bdr.created_at DESC
                LIMIT %s OFFSET %s;
            """, params)
            cols = [d[0] for d in cur.description]
            rows = [_row_to_dict(r, cols) for r in cur.fetchall()]

    return wrap_response(rows, meta={"page": page, "limit": limit})


@router.get("/{report_id}/download")
def download_report(report_id: str, _user: dict = Depends(get_current_user)):
    """Serve the Business Discovery Report as a .md file download."""
    report = _fetch_report(report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    markdown = _fetch_markdown(report_id)
    if not markdown:
        # Fallback: generate minimal markdown from the report fields
        company = report.get("company_name", "Unknown")
        markdown = f"# Business Discovery Report: {company}\n\n_Report content not available._\n"

    company_name = report.get("company_name", "company").replace(" ", "-").lower()
    filename = f"{company_name}-discovery-report.md"

    return Response(
        content=markdown.encode("utf-8"),
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{report_id}")
def get_report(report_id: str, _user: dict = Depends(get_current_user)):
    """Return the full report JSON and its Markdown content."""
    report = _fetch_report(report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    markdown = _fetch_markdown(report_id)
    return wrap_response({**report, "markdown": markdown})
