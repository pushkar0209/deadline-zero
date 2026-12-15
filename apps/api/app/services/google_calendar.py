from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.crypto import decrypt_secret, encrypt_secret
from app.models.integrations import CalendarSyncEvent, GoogleConnection

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_CALENDAR_EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/{calendar_id}/events"


def is_google_oauth_configured() -> bool:
    return bool(settings.google_client_id and settings.google_client_secret and settings.google_redirect_uri)


def build_google_authorize_url(state: str) -> str:
    params = {
        "client_id": settings.google_client_id or "",
        "redirect_uri": settings.google_redirect_uri or "",
        "response_type": "code",
        "scope": "https://www.googleapis.com/auth/calendar.events https://www.googleapis.com/auth/userinfo.email",
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


async def exchange_google_code(code: str) -> dict:
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": settings.google_redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        resp.raise_for_status()
        return resp.json()


async def _ensure_valid_access_token(db: AsyncSession, conn: GoogleConnection) -> str:
    now = datetime.now(UTC)
    if conn.token_expires_at and conn.token_expires_at > now + timedelta(minutes=2):
        return decrypt_secret(conn.encrypted_access_token)

    if not conn.encrypted_refresh_token or not is_google_oauth_configured():
        return decrypt_secret(conn.encrypted_access_token)

    refresh_token = decrypt_secret(conn.encrypted_refresh_token)
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )
        resp.raise_for_status()
        data = resp.json()
    new_token = data["access_token"]
    conn.encrypted_access_token = encrypt_secret(new_token)
    conn.token_expires_at = now + timedelta(seconds=int(data.get("expires_in", 3600)))
    await db.flush()
    return new_token


async def upsert_google_calendar_event(
    db: AsyncSession,
    *,
    conn: GoogleConnection,
    user_id,
    title: str,
    description: str,
    start_at: datetime,
    reminder_minutes: int = 1440,
    opportunity_id=None,
    application_id=None,
    event_type: str = "deadline",
) -> CalendarSyncEvent:
    existing = None
    if opportunity_id is not None:
        existing = (
            await db.execute(
                select(CalendarSyncEvent).where(
                    CalendarSyncEvent.user_id == user_id,
                    CalendarSyncEvent.opportunity_id == opportunity_id,
                    CalendarSyncEvent.event_type == event_type,
                )
            )
        ).scalar_one_or_none()

    access_token = await _ensure_valid_access_token(db, conn)
    end_at = start_at + timedelta(hours=1)
    event_body = {
        "summary": f"[DEADLINE ZERO] {title}",
        "description": description,
        "start": {"dateTime": start_at.isoformat(), "timeZone": "UTC"},
        "end": {"dateTime": end_at.isoformat(), "timeZone": "UTC"},
        "reminders": {
            "useDefault": False,
            "overrides": [{"method": "popup", "minutes": reminder_minutes}],
        },
    }
    base_url = GOOGLE_CALENDAR_EVENTS_URL.format(calendar_id=conn.calendar_id or "primary")
    headers = {"Authorization": f"Bearer {access_token}"}

    async with httpx.AsyncClient(timeout=15.0) as client:
        if existing is not None:
            resp = await client.patch(f"{base_url}/{existing.external_event_id}", headers=headers, json=event_body)
            resp.raise_for_status()
            ext_id = existing.external_event_id
        else:
            resp = await client.post(base_url, headers=headers, json=event_body)
            resp.raise_for_status()
            ext_id = resp.json()["id"]

    now = datetime.now(UTC)
    if existing is None:
        existing = CalendarSyncEvent(
            user_id=user_id,
            opportunity_id=opportunity_id,
            application_id=application_id,
            event_type=event_type,
            external_event_id=ext_id,
            title=title[:320],
            event_start_at=start_at,
            reminder_minutes=reminder_minutes,
            sync_status="synced",
            last_synced_at=now,
        )
        db.add(existing)
    else:
        existing.title = title[:320]
        existing.event_start_at = start_at
        existing.reminder_minutes = reminder_minutes
        existing.sync_status = "synced"
        existing.last_synced_at = now
    conn.last_synced_at = now
    conn.last_error = None
    await db.flush()
    return existing


async def delete_google_calendar_event(db: AsyncSession, *, conn: GoogleConnection, sync_row: CalendarSyncEvent) -> None:
    access_token = await _ensure_valid_access_token(db, conn)
    base_url = GOOGLE_CALENDAR_EVENTS_URL.format(calendar_id=conn.calendar_id or "primary")
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.delete(
            f"{base_url}/{sync_row.external_event_id}",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if resp.status_code not in (200, 204, 404):
            resp.raise_for_status()
    await db.delete(sync_row)
