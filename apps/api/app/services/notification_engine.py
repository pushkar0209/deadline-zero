import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.bids import Notification
from app.models.integrations import NotificationDeliveryLog, NotificationPreference
from app.models.student_platform import StudentApplication
from app.models.user import User
from app.services.email_service import is_email_configured, send_email_notification


def render_opportunity_email_html(
    *,
    heading: str,
    opportunity_title: str,
    organization: str,
    reason: str,
    deadline_str: str,
    apply_url: str,
) -> str:
    dashboard_url = f"{settings.frontend_base_url.rstrip('/')}/dashboard"
    return f"""
    <div style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;padding:24px;border:1px solid #e4e8f2;border-radius:12px;">
      <div style="font-size:12px;font-weight:700;letter-spacing:1.4px;color:#635bff;">DEADLINE ZERO</div>
      <h2 style="margin:8px 0 12px;color:#131c31;">{heading}</h2>
      <div style="background:#f8f9fe;border:1px solid #e4e8f2;border-radius:10px;padding:16px;margin-bottom:16px;">
        <p style="margin:0 0 6px;font-weight:700;color:#131c31;">{opportunity_title}</p>
        <p style="margin:0 0 6px;color:#647189;font-size:13px;">Organization: {organization}</p>
        <p style="margin:0 0 6px;color:#647189;font-size:13px;">Deadline: <strong>{deadline_str}</strong></p>
        <p style="margin:0;color:#334155;font-size:13px;">{reason}</p>
      </div>
      <div style="display:flex;gap:12px;">
        <a href="{apply_url}" style="background:#635bff;color:#ffffff;padding:10px 16px;border-radius:8px;text-decoration:none;font-size:13px;font-weight:700;">Official Apply Link</a>
        <a href="{dashboard_url}" style="border:1px solid #e4e8f2;color:#131c31;padding:10px 16px;border-radius:8px;text-decoration:none;font-size:13px;font-weight:700;">Open Dashboard</a>
      </div>
    </div>
    """


def _is_in_quiet_hours(pref: NotificationPreference, now_utc: datetime) -> bool:
    if pref.quiet_hours_start is None or pref.quiet_hours_end is None:
        return False
    hour = now_utc.hour
    start, end = pref.quiet_hours_start, pref.quiet_hours_end
    if start <= end:
        return start <= hour < end
    return hour >= start or hour < end


async def dispatch_smart_notification(
    db: AsyncSession,
    *,
    user: User,
    pref: NotificationPreference | None,
    notification_type: str,
    dedup_key: str,
    title: str,
    message: str,
    opportunity_id=None,
    apply_url: str | None = None,
    organization: str = "DEADLINE ZERO",
    deadline_str: str = "Check portal",
) -> bool:
    existing = (
        await db.execute(
            select(NotificationDeliveryLog).where(NotificationDeliveryLog.dedup_key == dedup_key)
        )
    ).scalar_one_or_none()
    if existing is not None:
        return False

    now = datetime.now(UTC)
    if pref is None or pref.in_app_enabled:
        db.add(
            Notification(
                user_id=user.id,
                opportunity_id=opportunity_id,
                notification_type=notification_type,
                channel="in_app",
                title=title,
                message=message,
                scheduled_for=now,
            )
        )

    email_sent = False
    should_email = (
        is_email_configured()
        and user.email
        and (pref is None or (pref.email_enabled and not pref.unsubscribed_email and not _is_in_quiet_hours(pref, now)))
    )
    if should_email:
        html = render_opportunity_email_html(
            heading=title,
            opportunity_title=title,
            organization=organization,
            reason=message,
            deadline_str=deadline_str,
            apply_url=apply_url or f"{settings.frontend_base_url.rstrip('/')}/opportunities",
        )
        for attempt in range(2):
            ok = await send_email_notification(
                to_email=user.email,
                subject=f"[DEADLINE ZERO] {title}",
                html_body=html,
                text_body=message,
            )
            if ok:
                email_sent = True
                break
            await asyncio.sleep(0.3 * (attempt + 1))

    db.add(
        NotificationDeliveryLog(
            user_id=user.id,
            channel="email" if email_sent else "in_app",
            notification_type=notification_type,
            dedup_key=dedup_key,
            status="sent",
            attempt_count=1,
        )
    )
    return True


async def run_smart_deadline_reminders(db: AsyncSession) -> int:
    now = datetime.now(UTC)
    prefs_map = {
        p.user_id: p
        for p in (await db.execute(select(NotificationPreference))).scalars().all()
    }
    apps = (
        await db.execute(
            select(StudentApplication).where(
                StudentApplication.deadline_at.is_not(None),
                StudentApplication.deadline_at >= now,
                StudentApplication.deadline_at <= now + timedelta(days=8),
            )
        )
    ).scalars().all()

    sent_count = 0
    for app_row in apps:
        pref = prefs_map.get(app_row.user_id)
        schedule_days = pref.reminder_days if pref else [7, 3, 1, 0]
        days_left = max(0, (app_row.deadline_at - now).days)
        if days_left not in schedule_days:
            continue
        user = (await db.execute(select(User).where(User.id == app_row.user_id))).scalar_one_or_none()
        if user is None:
            continue
        dedup_key = f"app-deadline:{app_row.id}:d{days_left}"
        ok = await dispatch_smart_notification(
            db,
            user=user,
            pref=pref,
            notification_type="deadline_approaching",
            dedup_key=dedup_key,
            title=f"Deadline in {days_left}d: {app_row.title}",
            message=f"{app_row.title} ({app_row.organization_name}) closes on {app_row.deadline_at.strftime('%Y-%m-%d %H:%M UTC')}.",
            opportunity_id=app_row.opportunity_id,
            apply_url=app_row.application_url,
            organization=app_row.organization_name,
            deadline_str=app_row.deadline_at.strftime("%Y-%m-%d %H:%M UTC"),
        )
        if ok:
            sent_count += 1
    return sent_count
