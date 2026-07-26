"""Episodic memory: PostgreSQL-backed duplicate campaign detection."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from asyncpg import Connection


async def find_recent_campaign(
    conn: Connection,
    bdr_report_id: uuid.UUID,
    decision_maker_id: uuid.UUID | None,
    window_days: int,
) -> uuid.UUID | None:
    """Return the most recent campaign ID for the same report+contact within the window."""
    cutoff = datetime.now(tz=timezone.utc) - timedelta(days=window_days)

    if decision_maker_id is not None:
        row = await conn.fetchrow(
            """
            SELECT id FROM outreach_campaigns
            WHERE bdr_report_id = $1
              AND decision_maker_id = $2
              AND created_at >= $3
            ORDER BY created_at DESC
            LIMIT 1
            """,
            bdr_report_id,
            decision_maker_id,
            cutoff,
        )
    else:
        row = await conn.fetchrow(
            """
            SELECT id FROM outreach_campaigns
            WHERE bdr_report_id = $1
              AND decision_maker_id IS NULL
              AND created_at >= $3
            ORDER BY created_at DESC
            LIMIT 1
            """,
            bdr_report_id,
            cutoff,
        )

    return row["id"] if row else None
