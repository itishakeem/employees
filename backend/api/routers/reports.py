"""Reports endpoints.

GET /api/reports                  — list reports (paginated, filterable by company)
GET /api/reports/{id}             — full report JSON + markdown content
GET /api/reports/{id}/download    — serve .md file as attachment
GET /api/reports/{id}/pdf         — serve rendered PDF
"""
from __future__ import annotations

import io
import re
import textwrap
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
    return {k: str(v) if (v is not None and hasattr(v, "hex")) else v for k, v in d.items()}


def _fetch_report(report_id: str) -> dict | None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT bdr.*, qc.company_name, qc.industry, qc.company_domain
                FROM business_discovery_reports bdr
                JOIN qualified_companies qc ON qc.id = bdr.qualified_company_id
                WHERE bdr.id = %s;
                """,
                (report_id,),
            )
            row = cur.fetchone()
            if not row:
                return None
            cols = [d[0] for d in cur.description]
            return _row_to_dict(row, cols)


def _get_markdown(report_id: str) -> str | None:
    """Fetch stored markdown from migration-010 markdown_content column."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT markdown_content FROM business_discovery_reports WHERE id = %s;",
                (report_id,),
            )
            row = cur.fetchone()
            return row[0] if row else None


def _sanitize(text: str) -> str:
    """Replace common Unicode characters that fall outside Latin-1 (Helvetica's range)."""
    _MAP = {
        "—": " - ", "–": " - ",    # em/en dash
        "‘": "'",   "’": "'",      # curly single quotes
        "“": '"',   "”": '"',      # curly double quotes
        "…": "...",                      # ellipsis
        "•": "*",   "·": "*",      # bullets
        " ": " ",                        # non-breaking space
        "→": "->",  "←": "<-",     # arrows
    }
    for ch, rep in _MAP.items():
        text = text.replace(ch, rep)
    return text.encode("latin-1", errors="replace").decode("latin-1")


def _markdown_to_pdf(markdown_text: str, company_name: str) -> bytes:
    """Convert a Markdown string to a PDF binary using fpdf2."""
    from fpdf import FPDF

    class PDF(FPDF):
        def header(self):
            self.set_font("Helvetica", "B", 10)
            self.set_text_color(80, 80, 80)
            self.cell(0, 8, "TechNova OS - Business Discovery Report", align="R")
            self.ln(4)

        def footer(self):
            self.set_y(-12)
            self.set_font("Helvetica", "", 8)
            self.set_text_color(150, 150, 150)
            self.cell(0, 8, f"Page {self.page_no()}", align="C")

    pdf = PDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_margins(left=15, top=15, right=15)
    pdf.add_page()

    # Content width — computed once, used for all multi_cell calls
    cw = pdf.w - pdf.l_margin - pdf.r_margin

    def _write(h: float, text: str) -> None:
        """Write a line, always starting from the left margin."""
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(cw, h, _sanitize(text))

    def _inline(text: str) -> str:
        """Strip bold/italic markers."""
        text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
        return re.sub(r"\*(.+?)\*", r"\1", text)

    # Simple Markdown renderer (handles #/##/###, bold/italic, bullet lists, ---/===)
    for line in markdown_text.splitlines():
        stripped = line.rstrip()

        if stripped.startswith("### "):
            pdf.set_font("Helvetica", "B", 12)
            pdf.set_text_color(60, 60, 120)
            pdf.ln(3)
            _write(6, stripped[4:])
            pdf.set_text_color(0, 0, 0)

        elif stripped.startswith("## "):
            pdf.set_font("Helvetica", "B", 14)
            pdf.set_text_color(30, 80, 160)
            pdf.ln(4)
            _write(7, stripped[3:])
            pdf.set_text_color(0, 0, 0)

        elif stripped.startswith("# "):
            pdf.set_font("Helvetica", "B", 18)
            pdf.set_text_color(20, 60, 140)
            pdf.ln(5)
            _write(9, stripped[2:])
            pdf.set_text_color(0, 0, 0)
            pdf.ln(2)

        elif stripped.startswith("- ") or stripped.startswith("* "):
            pdf.set_font("Helvetica", "", 10)
            _write(5, f"  *  {_inline(stripped[2:])}")

        elif stripped.startswith("---") or stripped.startswith("==="):
            pdf.ln(2)

        elif stripped == "":
            pdf.ln(3)

        else:
            pdf.set_font("Helvetica", "", 10)
            _write(5, _inline(stripped))

    return pdf.output()


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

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
            cur.execute(
                f"""
                SELECT bdr.id, bdr.created_at, bdr.completion_status,
                       bdr.overall_confidence_score,
                       qc.company_name, qc.industry
                FROM business_discovery_reports bdr
                JOIN qualified_companies qc ON qc.id = bdr.qualified_company_id
                {where_sql}
                ORDER BY bdr.created_at DESC
                LIMIT %s OFFSET %s;
                """,
                params,
            )
            cols = [d[0] for d in cur.description]
            rows = [_row_to_dict(r, cols) for r in cur.fetchall()]

    return wrap_response(rows, meta={"page": page, "limit": limit})


@router.get("/{report_id}/download")
def download_report(report_id: str, _user: dict = Depends(get_current_user)):
    """Serve the Business Discovery Report as a .md file download."""
    report = _fetch_report(report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    markdown = _get_markdown(report_id) or f"# {report.get('company_name', 'Company')}\n\n_Report not yet rendered._\n"
    company_name = report.get("company_name", "company").replace(" ", "-").lower()

    return Response(
        content=markdown.encode("utf-8"),
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{company_name}-report.md"'},
    )


@router.get("/{report_id}/pdf")
def download_report_pdf(report_id: str, _user: dict = Depends(get_current_user)):
    """Render and serve the Business Discovery Report as a PDF."""
    report = _fetch_report(report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    markdown = _get_markdown(report_id)
    if not markdown:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report markdown not yet generated")

    company_name = report.get("company_name", "Company")
    try:
        pdf_bytes = _markdown_to_pdf(markdown, company_name)
    except Exception as exc:
        log.error("PDF generation failed", extra={"report_id": report_id, "error": str(exc)})
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"PDF generation failed: {exc}")

    safe_name = company_name.replace(" ", "-").lower()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}-report.pdf"'},
    )


@router.get("/{report_id}")
def get_report(report_id: str, _user: dict = Depends(get_current_user)):
    """Return the full report JSON and its Markdown content."""
    report = _fetch_report(report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    markdown = _get_markdown(report_id)
    return wrap_response({**report, "markdown": markdown})
