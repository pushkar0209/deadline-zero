from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db_session
from app.models.integrations import NotificationDeliveryLog, NotificationPreference
from app.models.user import User

router = APIRouter(prefix="/student/notifications", tags=["smart-notifications"])


class NotificationPreferenceUpdate(BaseModel):
    in_app_enabled: bool = True
    email_enabled: bool = True
    telegram_chat_id: str | None = Field(default=None, max_length=120)
    whatsapp_number: str | None = Field(default=None, max_length=32)
    immediate_alerts: bool = True
    daily_digest: bool = True
    weekly_digest: bool = True
    reminder_days: list[int] = Field(default_factory=lambda: [7, 3, 1, 0])
    quiet_hours_start: int | None = Field(default=None, ge=0, le=23)
    quiet_hours_end: int | None = Field(default=None, ge=0, le=23)
    preferred_categories: list[str] = Field(default_factory=list)
    min_match_score: int = Field(default=50, ge=0, le=100)
    unsubscribed_email: bool = False


async def _get_or_create_pref(db: AsyncSession, user_id) -> NotificationPreference:
    pref = (
        await db.execute(select(NotificationPreference).where(NotificationPreference.user_id == user_id))
    ).scalar_one_or_none()
    if pref is None:
        pref = NotificationPreference(user_id=user_id)
        db.add(pref)
        await db.flush()
    return pref


def _serialize_pref(pref: NotificationPreference) -> dict:
    return {
        "in_app_enabled": pref.in_app_enabled,
        "email_enabled": pref.email_enabled,
        "telegram_chat_id": pref.telegram_chat_id,
        "whatsapp_number": pref.whatsapp_number,
        "immediate_alerts": pref.immediate_alerts,
        "daily_digest": pref.daily_digest,
        "weekly_digest": pref.weekly_digest,
        "reminder_days": pref.reminder_days,
        "quiet_hours_start": pref.quiet_hours_start,
        "quiet_hours_end": pref.quiet_hours_end,
        "preferred_categories": pref.preferred_categories,
        "min_match_score": pref.min_match_score,
        "unsubscribed_email": pref.unsubscribed_email,
    }


@router.get("/preferences")
async def get_notification_preferences(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    pref = await _get_or_create_pref(db, current_user.id)
    await db.commit()
    return _serialize_pref(pref)


@router.put("/preferences")
async def update_notification_preferences(
    payload: NotificationPreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    pref = await _get_or_create_pref(db, current_user.id)
    for field, value in payload.model_dump().items():
        setattr(pref, field, value)
    await db.commit()
    await db.refresh(pref)
    return _serialize_pref(pref)


@router.get("/delivery-logs")
async def list_notification_delivery_logs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    rows = (
        await db.execute(
            select(NotificationDeliveryLog)
            .where(NotificationDeliveryLog.user_id == current_user.id)
            .order_by(NotificationDeliveryLog.sent_at.desc())
            .limit(30)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "channel": r.channel,
            "notification_type": r.notification_type,
            "status": r.status,
            "sent_at": r.sent_at.isoformat(),
        }
        for r in rows
    ]
