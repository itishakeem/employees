"""ResearchAssignment repository for BDS-001.

Enforces valid stage transitions at the persistence layer so no workflow
module can skip stages or apply illegal state changes.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from src.memory.db import get_connection

# Valid forward transitions per data-model.md state machine
VALID_TRANSITIONS: dict[str, list[str]] = {
    "pending":          ["planning"],
    "planning":         ["discovery"],
    "discovery":        ["qualification"],
    "qualification":    ["research"],
    "research":         ["decision_makers"],
    "decision_makers":  ["analysis"],
    "analysis":         ["bottlenecks"],
    "bottlenecks":      ["opportunities"],
    "opportunities":    ["roi"],
    "roi":              ["reporting"],
    "reporting":        ["complete"],
    "complete":         [],
    "escalated":        [],  # resume via mark_resumed()
    "closed":           [],
}

# Any stage may transition to escalated
_ESCALATABLE = set(VALID_TRANSITIONS.keys()) - {"complete", "escalated", "closed"}


class InvalidTransitionError(Exception):
    pass


class AssignmentNotFoundError(Exception):
    pass


class AssignmentRepository:
    def create(
        self,
        icp_id: str,
        target_industry: str,
        geographic_region: str,
        research_objective: str,
        sales_manager_id: str,
        company_size_min: int | None = None,
        company_size_max: int | None = None,
    ) -> dict:
        """Create a new ResearchAssignment in 'pending' state. Returns the created record."""
        assignment_id = str(uuid.uuid4())
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO research_assignments
                        (id, icp_id, target_industry, geographic_region, research_objective,
                         sales_manager_id, company_size_min, company_size_max,
                         stage, status, assigned_to)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'pending', 'in_progress', 'BDS-001')
                    RETURNING *;
                    """,
                    (
                        assignment_id, icp_id, target_industry, geographic_region,
                        research_objective, sales_manager_id,
                        company_size_min, company_size_max,
                    ),
                )
                row = cur.fetchone()
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))

    def get_by_id(self, assignment_id: str) -> dict:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM research_assignments WHERE id = %s;",
                    (assignment_id,),
                )
                row = cur.fetchone()
                if not row:
                    raise AssignmentNotFoundError(assignment_id)
                return dict(zip([d[0] for d in cur.description], row))

    def update_stage(self, assignment_id: str, new_stage: str) -> dict:
        """Advance the assignment to *new_stage*, enforcing valid transitions."""
        current = self.get_by_id(assignment_id)
        current_stage = current["stage"]

        allowed = VALID_TRANSITIONS.get(current_stage, [])
        if new_stage not in allowed:
            raise InvalidTransitionError(
                f"Cannot transition '{current_stage}' → '{new_stage}'. "
                f"Allowed from '{current_stage}': {allowed or ['(none — terminal)']}"
            )

        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE research_assignments SET stage = %s WHERE id = %s RETURNING *;",
                    (new_stage, assignment_id),
                )
                row = cur.fetchone()
                return dict(zip([d[0] for d in cur.description], row))

    def update_status(self, assignment_id: str, status: str) -> dict:
        """Update status independently of stage (e.g. mark needs_validation)."""
        valid_statuses = {"in_progress", "needs_validation", "complete", "rework_required"}
        if status not in valid_statuses:
            raise ValueError(f"Invalid status '{status}'. Must be one of: {valid_statuses}")

        with get_connection() as conn:
            with conn.cursor() as cur:
                extra_sql = ", completed_at = NOW()" if status == "complete" else ""
                cur.execute(
                    f"UPDATE research_assignments SET status = %s{extra_sql} "
                    "WHERE id = %s RETURNING *;",
                    (status, assignment_id),
                )
                row = cur.fetchone()
                if not row:
                    raise AssignmentNotFoundError(assignment_id)
                return dict(zip([d[0] for d in cur.description], row))

    def mark_escalated(self, assignment_id: str) -> dict:
        """Move assignment to 'escalated' stage (valid from any non-terminal stage)."""
        current = self.get_by_id(assignment_id)
        if current["stage"] not in _ESCALATABLE:
            raise InvalidTransitionError(
                f"Cannot escalate from terminal stage '{current['stage']}'."
            )
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE research_assignments SET stage = 'escalated' WHERE id = %s RETURNING *;",
                    (assignment_id,),
                )
                row = cur.fetchone()
                return dict(zip([d[0] for d in cur.description], row))

    def mark_resumed(self, assignment_id: str, resume_stage: str) -> dict:
        """Resume an escalated assignment at a specific stage."""
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE research_assignments SET stage = %s, status = 'in_progress' "
                    "WHERE id = %s AND stage = 'escalated' RETURNING *;",
                    (resume_stage, assignment_id),
                )
                row = cur.fetchone()
                if not row:
                    raise AssignmentNotFoundError(
                        f"Assignment {assignment_id} is not in escalated state."
                    )
                return dict(zip([d[0] for d in cur.description], row))

    def list_by_sales_manager(self, sales_manager_id: str, status: str | None = None) -> list[dict]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                if status:
                    cur.execute(
                        "SELECT * FROM research_assignments WHERE sales_manager_id = %s "
                        "AND status = %s ORDER BY created_at DESC;",
                        (sales_manager_id, status),
                    )
                else:
                    cur.execute(
                        "SELECT * FROM research_assignments WHERE sales_manager_id = %s "
                        "ORDER BY created_at DESC;",
                        (sales_manager_id,),
                    )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]
