import asyncio
import contextlib
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models.student_platform import OpportunitySource
from app.services.notification_engine import run_smart_deadline_reminders
from app.services.opportunity_ingestion import (
    expire_past_opportunities,
    seed_default_official_sources,
    sync_opportunity_source,
)

logger = logging.getLogger("deadline_zero.scheduler")


async def run_deadline_reminder_sweep() -> int:
    """Create in-app and optional email reminders for deadlines approaching within user alert window."""
    async with AsyncSessionLocal() as db:
        created_count = await run_smart_deadline_reminders(db)
        await expire_past_opportunities(db)
        await db.commit()
    return created_count


async def run_due_source_syncs() -> int:
    synced = 0
    now = datetime.now(UTC)
    async with AsyncSessionLocal() as db:
        await seed_default_official_sources(db)
        sources = (
            await db.execute(
                select(OpportunitySource).where(OpportunitySource.is_active.is_(True))
            )
        ).scalars().all()
        for source in sources:
            if source.last_synced_at is None or (
                now - source.last_synced_at
            ) >= timedelta(minutes=source.sync_interval_minutes):
                await sync_opportunity_source(db, source)
                synced += 1
    return synced


async def scheduler_loop(stop_event: asyncio.Event) -> None:
    interval_seconds = max(60, settings.scheduler_interval_minutes * 60)
    while not stop_event.is_set():
        try:
            await run_deadline_reminder_sweep()
            await run_due_source_syncs()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Background scheduler cycle error: %s", exc)
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop_event.wait(), timeout=interval_seconds)
