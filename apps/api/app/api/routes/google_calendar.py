import uuid
from datetime import UTC, datetime, timedelta

import httpx
import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.crypto import encrypt_secret
from app.db.session import get_db_session
from app.models.integrations import CalendarSyncEvent, GoogleConnection
from app.models.radar import Opportunity
from app.models.user import User
from app.services.audit import record_audit_log
from app.services.google_calendar import (
    build_google_authorize_url,
    delete_google_calendar_event,
    exchange_google_code,
    is_google_oauth_configured,
    upsert_google_calendar_event,
)

router = APIRouter(prefix="/integrations/google", tags=["google-calendar"])


class GooglePrefsUpdate(BaseModel):
    sync_mode: str = Field(default="manual", pattern="^(manual|auto)$")
    synced_categories: list[str] = Field(default_factory=list)


class SyncOpportunityCalendarRequest(BaseModel):
    reminder_minutes: int = Field(default=1440, ge=5, le=20160)
    event_type: str = Field(default="deadline", max_length=48)


@router.get("/status")
async def google_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    conn = (
        await db.execute(select(GoogleConnection).where(GoogleConnection.user_id == current_user.id))
    ).scalar_one_or_none()
    events = (
        await db.execute(
            select(CalendarSyncEvent)
            .where(CalendarSyncEvent.user_id == current_user.id)
            .order_by(CalendarSyncEvent.event_start_at.asc())
        )
    ).scalars().all()
    return {
        "oauth_configured": is_google_oauth_configured(),
        "connected": bool(conn and conn.is_active),
        "google_email": conn.google_email if conn else None,
        "sync_mode": conn.sync_mode if conn else "manual",
        "synced_categories": conn.synced_categories if conn else [],
        "last_synced_at": conn.last_synced_at.isoformat() if conn and conn.last_synced_at else None,
        "last_error": conn.last_error if conn else None,
        "events": [
            {
                "id": str(e.id),
                "opportunity_id": str(e.opportunity_id) if e.opportunity_id else None,
                "title": e.title,
                "event_type": e.event_type,
                "event_start_at": e.event_start_at.isoformat(),
                "reminder_minutes": e.reminder_minutes,
                "sync_status": e.sync_status,
            }
            for e in events
        ],
    }


@router.get("/connect-url")
async def google_connect_url(current_user: User = Depends(get_current_user)) -> dict:
    if not is_google_oauth_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google Calendar OAuth credentials are not configured on the server.",
        )
    state = jwt.encode(
        {"sub": str(current_user.id), "exp": datetime.now(UTC) + timedelta(minutes=10)},
        settings.secret_key,
        algorithm=settings.jwt_algorithm,
    )
    return {"authorize_url": build_google_authorize_url(state)}


@router.get("/callback")
async def google_oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_db_session),
):
    try:
        decoded = jwt.decode(state, settings.secret_key, algorithms=[settings.jwt_algorithm])
        user_id = uuid.UUID(decoded["sub"])
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid OAuth state") from exc

    tokens = await exchange_google_code(code)
    access_token = tokens.get("access_token")
    if not access_token:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing access token from Google")

    google_email = None
    async with httpx.AsyncClient(timeout=10.0) as client:
        me_resp = await client.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if me_resp.status_code == 200:
            google_email = me_resp.json().get("email")

    conn = (
        await db.execute(select(GoogleConnection).where(GoogleConnection.user_id == user_id))
    ).scalar_one_or_none()
    now = datetime.now(UTC)
    expires_at = now + timedelta(seconds=int(tokens.get("expires_in", 3600)))
    if conn is None:
        conn = GoogleConnection(
            user_id=user_id,
            google_email=google_email,
            encrypted_access_token=encrypt_secret(access_token),
            encrypted_refresh_token=(
                encrypt_secret(tokens["refresh_token"]) if tokens.get("refresh_token") else None
            ),
            token_expires_at=expires_at,
            is_active=True,
        )
        db.add(conn)
    else:
        conn.google_email = google_email or conn.google_email
        conn.encrypted_access_token = encrypt_secret(access_token)
        if tokens.get("refresh_token"):
            conn.encrypted_refresh_token = encrypt_secret(tokens["refresh_token"])
        conn.token_expires_at = expires_at
        conn.is_active = True
        conn.last_error = None

    await record_audit_log(db, action="google.connected", actor_user_id=user_id, target_type="google_connection", target_id=str(user_id))
    await db.commit()
    return RedirectResponse(url=f"{settings.frontend_base_url.rstrip('/')}/connected-accounts?google=connected")


@router.put("/preferences")
async def update_google_preferences(
    payload: GooglePrefsUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    conn = (
        await db.execute(select(GoogleConnection).where(GoogleConnection.user_id == current_user.id))
    ).scalar_one_or_none()
    if conn is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Google Calendar is not connected")
    conn.sync_mode = payload.sync_mode
    conn.synced_categories = payload.synced_categories
    await db.commit()
    return {"sync_mode": conn.sync_mode, "synced_categories": conn.synced_categories}


@router.post("/sync-opportunity/{opportunity_id}")
async def sync_opportunity_to_google_calendar(
    opportunity_id: uuid.UUID,
    payload: SyncOpportunityCalendarRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    conn = (
        await db.execute(select(GoogleConnection).where(GoogleConnection.user_id == current_user.id))
    ).scalar_one_or_none()
    if conn is None or not conn.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Connect Google Calendar first")
    opp = (await db.execute(select(Opportunity).where(Opportunity.id == opportunity_id))).scalar_one_or_none()
    if opp is None or opp.submission_deadline is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Opportunity has no deadline to sync")

    try:
        synced = await upsert_google_calendar_event(
            db,
            conn=conn,
            user_id=current_user.id,
            title=opp.title,
            description=f"{opp.issuing_authority} — Official link: {opp.official_apply_url or opp.original_url}",
            start_at=opp.submission_deadline,
            reminder_minutes=payload.reminder_minutes,
            opportunity_id=opp.id,
            event_type=payload.event_type,
        )
        await db.commit()
    except httpx.HTTPError as exc:
        conn.last_error = str(exc)[:300]
        await db.commit()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Google Calendar sync failed") from exc

    return {"id": str(synced.id), "external_event_id": synced.external_event_id, "sync_status": synced.sync_status}


@router.delete("/events/{sync_event_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_synced_calendar_event(
    sync_event_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    conn = (
        await db.execute(select(GoogleConnection).where(GoogleConnection.user_id == current_user.id))
    ).scalar_one_or_none()
    row = (
        await db.execute(
            select(CalendarSyncEvent).where(
                CalendarSyncEvent.id == sync_event_id, CalendarSyncEvent.user_id == current_user.id
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Synced event not found")
    if conn is not None:
        await delete_google_calendar_event(db, conn=conn, sync_row=row)
    else:
        await db.delete(row)
    await db.commit()


@router.delete("/disconnect", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect_google_calendar(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    conn = (
        await db.execute(select(GoogleConnection).where(GoogleConnection.user_id == current_user.id))
    ).scalar_one_or_none()
    if conn is not None:
        await db.delete(conn)
        await record_audit_log(db, action="google.disconnected", actor_user_id=current_user.id, target_type="google_connection", target_id=str(current_user.id))
        await db.commit()
