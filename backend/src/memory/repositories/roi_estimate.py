"""ROIEstimate repository for BDS-001.

Enforces:
  - assumptions list must have at least 1 item
  - at least one description field (time_saved, cost_reduction,
    efficiency_gain, or revenue_opportunity) must be populated
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)


class ROIEstimateRepository:

    def create(
        self,
        assignment_id: str,
        opportunity_id: str,
        assumptions: list[str],
        confidence_score: float = 0.0,
        qualified_company_id: str = "",   # kept for API compat — column removed from schema
        time_saved_description: str | None = None,
        cost_reduction_description: str | None = None,
        efficiency_gain_description: str | None = None,
        revenue_opportunity_description: str | None = None,
    ) -> dict:
        """Insert an ROIEstimate record.

        Raises ValueError if:
          - assumptions list is empty
          - all four description fields are empty/None
        """
        if not assumptions:
            raise ValueError("ROIEstimate requires at least one assumption")

        descriptions = [
            time_saved_description,
            cost_reduction_description,
            efficiency_gain_description,
            revenue_opportunity_description,
        ]
        if not any(d for d in descriptions):
            raise ValueError(
                "ROIEstimate requires at least one populated description field "
                "(time_saved, cost_reduction, efficiency_gain, or revenue_opportunity)"
            )

        record_id = str(uuid.uuid4())
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO roi_estimates (
                        id, assignment_id, opportunity_id,
                        assumptions, confidence_score,
                        time_saved_description, cost_reduction_description,
                        efficiency_gain_description, revenue_opportunity_description,
                        estimated_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING *;
                    """,
                    (
                        record_id,
                        assignment_id,
                        opportunity_id,
                        assumptions,             # text[] — pass list directly
                        min(max(float(confidence_score), 0.0), 1.0),
                        time_saved_description,
                        cost_reduction_description,
                        efficiency_gain_description,
                        revenue_opportunity_description,
                        datetime.now(timezone.utc),
                    ),
                )
                row = cur.fetchone()
                cols = [d[0] for d in cur.description]
                record = dict(zip(cols, row))

        log.info(
            "ROIEstimate created",
            extra={
                "assignment_id": assignment_id,
                "opportunity_id": opportunity_id,
                "assumption_count": len(assumptions),
            },
        )
        return record

    def get_by_opportunity(self, opportunity_id: str) -> dict | None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM roi_estimates WHERE opportunity_id = %s ORDER BY created_at DESC LIMIT 1;",
                    (opportunity_id,),
                )
                row = cur.fetchone()
                if not row:
                    return None
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))

    def get_by_assignment(self, assignment_id: str) -> list[dict]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM roi_estimates WHERE assignment_id = %s ORDER BY created_at DESC;",
                    (assignment_id,),
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]
