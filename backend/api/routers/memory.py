"""Memory Explorer endpoints.

GET /api/memory/working   — current working memory context
GET /api/memory/episodic  — paginated past discoveries
GET /api/memory/longterm  — Digital Employee Library + ICP definitions
GET /api/memory/semantic  — business terminology + industry knowledge
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from api.deps import get_current_user
from api.models.shared import wrap_response
from src.memory.db import get_connection
from src.memory.working import WorkingMemory
from src.utils.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/api/memory", tags=["memory"])

# Shared working memory reference — the orchestrator writes to this same instance.
# In production a more sophisticated session management is needed; for v1 this
# provides debug visibility into the most recent session context.
_global_working_memory = WorkingMemory()


def get_working_memory() -> WorkingMemory:
    return _global_working_memory


@router.get("/working")
def working_memory(_user: dict = Depends(get_current_user)):
    """Return the current in-process working memory context."""
    wm = get_working_memory()
    context = wm.get_context_for_prompt()
    return wrap_response({"context": context, "keys": list(context.keys()) if isinstance(context, dict) else []})


@router.get("/episodic")
def episodic_memory(page: int = 1, limit: int = 20, _user: dict = Depends(get_current_user)):
    """Return past discovery records from the episodic layer (qualified_companies)."""
    offset = (page - 1) * limit
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    qc.id, qc.company_name, qc.industry, qc.geographic_region,
                    qc.company_domain, qc.priority_score, qc.qualified_at,
                    bdr.completion_status, bdr.overall_confidence_score
                FROM qualified_companies qc
                LEFT JOIN business_discovery_reports bdr ON bdr.qualified_company_id = qc.id
                ORDER BY qc.qualified_at DESC
                LIMIT %s OFFSET %s;
            """, (limit, offset))
            cols = [d[0] for d in cur.description]
            rows = []
            for r in cur.fetchall():
                d = dict(zip(cols, r))
                d["id"] = str(d["id"])
                rows.append(d)
    return wrap_response(rows, meta={"page": page, "limit": limit})


@router.get("/longterm")
def longterm_memory(_user: dict = Depends(get_current_user)):
    """Return Digital Employee Library and active ICP definitions."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            # Digital Employee Library
            try:
                cur.execute("SELECT * FROM digital_employee_library ORDER BY name;")
                cols = [d[0] for d in cur.description]
                library = [dict(zip(cols, r)) for r in cur.fetchall()]
            except Exception:
                library = []

            # ICP definitions
            try:
                cur.execute("""
                    SELECT * FROM icp_definitions
                    WHERE superseded_at IS NULL
                    ORDER BY effective_from DESC;
                """)
                cols = [d[0] for d in cur.description]
                icps = []
                for r in cur.fetchall():
                    d = dict(zip(cols, r))
                    d["id"] = str(d["id"])
                    icps.append(d)
            except Exception:
                icps = []

            # Industry knowledge patterns
            try:
                cur.execute("SELECT * FROM industry_knowledge ORDER BY industry;")
                cols = [d[0] for d in cur.description]
                industry_patterns = [dict(zip(cols, r)) for r in cur.fetchall()]
            except Exception:
                industry_patterns = []

    return wrap_response({
        "digital_employee_library": library,
        "icp_definitions": icps,
        "industry_knowledge": industry_patterns,
    })


@router.get("/semantic")
def semantic_memory(_user: dict = Depends(get_current_user)):
    """Return business terminology and operational best practices."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            try:
                cur.execute("SELECT * FROM semantic_kv ORDER BY key;")
                cols = [d[0] for d in cur.description]
                records = [dict(zip(cols, r)) for r in cur.fetchall()]
            except Exception:
                records = []

    return wrap_response({"records": records, "count": len(records)})


@router.get("/{layer}")
def memory_layer(layer: str, _user: dict = Depends(get_current_user)):
    """Generic layer dispatcher — redirects to typed endpoints."""
    valid_layers = {"working", "episodic", "longterm", "semantic"}
    if layer not in valid_layers:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown memory layer '{layer}'. Valid: {sorted(valid_layers)}",
        )
    # Delegate to the specific handler
    dispatch = {
        "working": working_memory,
        "episodic": episodic_memory,
        "longterm": longterm_memory,
        "semantic": semantic_memory,
    }
    return dispatch[layer](_user)
