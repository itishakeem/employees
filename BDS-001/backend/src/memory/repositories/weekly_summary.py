"""WeeklyDiscoverySummary repository for BDS-001.

Persists weekly summary records produced every Friday (or on-demand).
Stored as JSONB in the weekly_discovery_summaries table.
"""
from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timezone

from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)


class WeeklySummaryRepository:

    def create(
        self,
        week_start: str,
        week_end: str,
        summary_payload: dict,
    ) -> dict:
        """Persist a WeeklyDiscoverySummary.

        Args:
            week_start: ISO 8601 date string (Monday), e.g. '2026-07-14'.
            week_end: ISO 8601 date string (Friday), e.g. '2026-07-18'.
            summary_payload: The validated weekly-summary-output dict.

        Returns:
            Persisted record dict with id, week_start, week_end, payload, created_at.
        """
        record_id = summary_payload.get("summary_id") or str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO weekly_discovery_summaries (
                        id, week_start, week_end, payload, created_at
                    ) VALUES (%s, %s, %s, %s::jsonb, %s)
                    ON CONFLICT (week_start) DO UPDATE
                        SET week_end = EXCLUDED.week_end,
                            payload = EXCLUDED.payload,
                            created_at = EXCLUDED.created_at
                    RETURNING *;
                    """,
                    (
                        record_id,
                        week_start,
                        week_end,
                        json.dumps(summary_payload),
                        now,
                    ),
                )
                row = cur.fetchone()
                cols = [d[0] for d in cur.description]
                record = dict(zip(cols, row))

        log.info(
            "WeeklyDiscoverySummary created",
            extra={"week_start": week_start, "week_end": week_end},
        )
        return record

    def get_by_week(self, week_start: str) -> dict | None:
        """Retrieve a weekly summary by week_start date.

        Returns:
            Persisted record dict or None if not found.
        """
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM weekly_discovery_summaries WHERE week_start = %s;",
                    (week_start,),
                )
                row = cur.fetchone()
                if not row:
                    return None
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))

    def list_recent(self, limit: int = 10) -> list[dict]:
        """Return the N most recent weekly summaries, newest first."""
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM weekly_discovery_summaries ORDER BY week_start DESC LIMIT %s;",
                    (limit,),
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]
