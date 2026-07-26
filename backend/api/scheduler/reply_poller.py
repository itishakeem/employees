"""APScheduler job — poll Gmail inbox every 5 minutes for prospect replies."""
from __future__ import annotations

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from src.utils.logging import get_logger

log = get_logger(__name__)


def register_reply_poller(scheduler: AsyncIOScheduler) -> None:
    """Add the inbox-reply polling job to an existing scheduler instance."""

    async def _job() -> None:
        try:
            import asyncio
            from employees.sdr_002.tools.check_inbox import check_inbox_replies
            await asyncio.to_thread(check_inbox_replies)
        except Exception as exc:
            log.error("Reply poller job error", extra={"error": str(exc)})

    scheduler.add_job(
        _job,
        trigger=IntervalTrigger(minutes=5),
        id="inbox_reply_poller",
        replace_existing=True,
    )
    log.info("APScheduler: inbox reply poller registered (every 5 min)")
