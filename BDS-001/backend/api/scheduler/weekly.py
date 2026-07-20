"""APScheduler weekly summary job — replaces n8n cron trigger (ADR-004).

Fires every Friday at 17:00 UTC and calls weekly_builder.build_weekly_summary()
for the current work week. Registered on FastAPI startup via the lifespan context.
"""
from __future__ import annotations

from datetime import date, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from src.utils.logging import get_logger

log = get_logger(__name__)

_scheduler: AsyncIOScheduler | None = None


async def _run_weekly_summary() -> None:
    """Build a weekly summary for the current week."""
    try:
        from src.reports.weekly_builder import build_weekly_summary

        today = date.today()
        # Week runs Monday–Friday; summary covers Mon–Fri of current week
        days_since_monday = today.weekday()
        week_start = today - timedelta(days=days_since_monday)
        week_end = week_start + timedelta(days=4)  # Friday

        log.info(
            "Weekly summary job triggered",
            extra={"week_start": str(week_start), "week_end": str(week_end)},
        )
        result = build_weekly_summary(
            week_start=week_start.isoformat(),
            week_end=week_end.isoformat(),
        )
        log.info(
            "Weekly summary complete",
            extra={"summary_id": result.get("summary_id", "unknown")},
        )
    except Exception as exc:
        log.error("Weekly summary job failed", extra={"error": str(exc)})


def start_scheduler() -> AsyncIOScheduler:
    """Create and start the APScheduler instance. Call on FastAPI startup."""
    global _scheduler
    _scheduler = AsyncIOScheduler()
    _scheduler.add_job(
        _run_weekly_summary,
        trigger=CronTrigger(day_of_week="fri", hour=17, minute=0, timezone="UTC"),
        id="weekly_summary",
        replace_existing=True,
    )
    _scheduler.start()
    log.info("APScheduler started — weekly summary job registered (Fri 17:00 UTC)")
    return _scheduler


def stop_scheduler() -> None:
    """Stop the scheduler gracefully. Call on FastAPI shutdown."""
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        log.info("APScheduler stopped")
