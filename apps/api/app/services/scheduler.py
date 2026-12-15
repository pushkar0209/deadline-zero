import asyncio
import contextlib
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models.bids import Notification
from app.models.student import CareerPreference
from app.models.student_platform import OpportunitySource, StudentApplication
from app.models.user import User
from app.services.email_service import is_email_configured, send_email_notification
from app.services.opportunity_ingestion import expire_past_opportunities, sync_opportunity_source

logger = logging.getLogger("deadline_zero.scheduler")


async def run_deadline_reminder_sweep() -> int:
    """Create in-app and optional email reminders for deadlines approaching within user alert window."""
    created_count = 0
    now = datetime.now(UTC)
    async with AsyncSessionLocal() as db:
        prefs_rows = (await db.execute(select(CareerPreference))).scalars().all()
        user_alert_days = {p.user_id: p.deadline_alert_days for p in prefs_rows}

        apps = (
            await db.execute(
                select(StudentApplication).where(
                    StudentApplication.deadline_at.is_not(None),
                    StudentApplication.deadline_at >= now,
                )
            )
        ).scalars().all()

        for app_row in apps:
            days = user_alert_days.get(app_row.user_id, 3)
            cutoff = now + timedelta(days=days)
            if not app_row.deadline_at or app_row.deadline_at > cutoff:
                continue
            title = f"Deadline Alert: {app_row.title}"
            existing = (
                await db.execute(
                    select(Notification).where(
                        Notification.user_id == app_row.user_id,
                        Notification.title == title,
                    )
                )
            ).scalar_one_or_none()
            if existing is not None:
                continue

            msg = (
                f"{app_row.title} ({app_row.organization_name}) closes on "
                f"{app_row.deadline_at.strftime('%Y-%m-%d %H:%M UTC')}."
            )
            db.add(
                Notification(
                    user_id=app_row.user_id,
                    opportunity_id=app_row.opportunity_id,
                    channel="in_app",
                    title=title,
                    message=msg,
                    scheduled_for=app_row.deadline_at,
                )
            )
            created_count += 1

            if is_email_configured():
                user = (
                    await db.execute(select(User).where(User.id == app_row.user_id))
                ).scalar_one_or_none()
                if user and user.email:
                    await send_email_notification(
                        to_email=user.email,
                        subject=f"[DEADLINE ZERO] {title}",
                        html_body=f"<p>{msg}</p><p>Open your Application Tracker to review.</p>",
                        text_body=msg,
                    )

        await expire_past_opportunities(db)
        await db.commit()
    return created_count


async def run_due_source_syncs() -> int:
    synced = 0
    now = datetime.now(UTC)
    async with AsyncSessionLocal() as db:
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
