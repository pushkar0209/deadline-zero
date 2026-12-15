import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db_session
from app.models.bids import Notification
from app.models.radar import Opportunity
from app.models.student import CareerPreference
from app.models.student_platform import (
    ApplicationStatus,
    ApplicationStatusHistory,
    SavedOpportunity,
    StudentApplication,
    StudentTeam,
    TeamMember,
)
from app.models.user import User

router = APIRouter(prefix="/student", tags=["student-productivity"])


class ApplicationCreateRequest(BaseModel):
    opportunity_id: uuid.UUID | None = None
    resume_document_id: uuid.UUID | None = None
    title: str = Field(min_length=2, max_length=320)
    organization_name: str = Field(min_length=2, max_length=240)
    application_url: str | None = Field(default=None, max_length=1000)
    status: ApplicationStatus = ApplicationStatus.SAVED
    deadline_at: datetime | None = None
    follow_up_at: datetime | None = None
    interview_details: str | None = None
    notes: str | None = None


class ApplicationUpdateRequest(BaseModel):
    status: ApplicationStatus | None = None
    deadline_at: datetime | None = None
    follow_up_at: datetime | None = None
    interview_details: str | None = None
    notes: str | None = None
    resume_document_id: uuid.UUID | None = None
    status_note: str | None = None


class TeamCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    opportunity_id: uuid.UUID | None = None
    project_idea: str | None = None
    max_members: int = Field(default=4, ge=2, le=10)


class TeamMemberAddRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    role: str = Field(default="member", max_length=64)


def _serialize_application(app_row: StudentApplication) -> dict:
    return {
        "id": str(app_row.id),
        "opportunity_id": str(app_row.opportunity_id) if app_row.opportunity_id else None,
        "resume_document_id": (
            str(app_row.resume_document_id) if app_row.resume_document_id else None
        ),
        "title": app_row.title,
        "organization_name": app_row.organization_name,
        "application_url": app_row.application_url,
        "status": app_row.status,
        "deadline_at": app_row.deadline_at.isoformat() if app_row.deadline_at else None,
        "applied_at": app_row.applied_at.isoformat() if app_row.applied_at else None,
        "follow_up_at": app_row.follow_up_at.isoformat() if app_row.follow_up_at else None,
        "interview_details": app_row.interview_details,
        "notes": app_row.notes,
        "created_at": app_row.created_at.isoformat(),
        "updated_at": app_row.updated_at.isoformat(),
    }


@router.get("/applications")
async def list_student_applications(
    status_filter: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    stmt = select(StudentApplication).where(StudentApplication.user_id == current_user.id)
    if status_filter:
        stmt = stmt.where(StudentApplication.status == status_filter.strip().lower())
    stmt = stmt.order_by(StudentApplication.updated_at.desc())
    rows = (await db.execute(stmt)).scalars().all()
    return [_serialize_application(r) for r in rows]


@router.post("/applications", status_code=status.HTTP_201_CREATED)
async def create_student_application(
    payload: ApplicationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    applied_at = datetime.now(UTC) if payload.status == ApplicationStatus.APPLIED else None
    app_row = StudentApplication(
        user_id=current_user.id,
        opportunity_id=payload.opportunity_id,
        resume_document_id=payload.resume_document_id,
        title=payload.title.strip(),
        organization_name=payload.organization_name.strip(),
        application_url=payload.application_url.strip() if payload.application_url else None,
        status=payload.status.value,
        deadline_at=payload.deadline_at,
        applied_at=applied_at,
        follow_up_at=payload.follow_up_at,
        interview_details=payload.interview_details,
        notes=payload.notes,
    )
    db.add(app_row)
    await db.flush()
    db.add(
        ApplicationStatusHistory(
            application_id=app_row.id,
            from_status=None,
            to_status=app_row.status,
            note="Application tracker entry created",
        )
    )
    await db.commit()
    await db.refresh(app_row)
    return _serialize_application(app_row)


@router.patch("/applications/{application_id}")
async def update_student_application(
    application_id: uuid.UUID,
    payload: ApplicationUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    app_row = (
        await db.execute(
            select(StudentApplication).where(
                StudentApplication.id == application_id,
                StudentApplication.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if app_row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")

    if payload.status is not None and payload.status.value != app_row.status:
        db.add(
            ApplicationStatusHistory(
                application_id=app_row.id,
                from_status=app_row.status,
                to_status=payload.status.value,
                note=payload.status_note,
            )
        )
        app_row.status = payload.status.value
        if payload.status == ApplicationStatus.APPLIED and app_row.applied_at is None:
            app_row.applied_at = datetime.now(UTC)

    if payload.deadline_at is not None:
        app_row.deadline_at = payload.deadline_at
    if payload.follow_up_at is not None:
        app_row.follow_up_at = payload.follow_up_at
    if payload.interview_details is not None:
        app_row.interview_details = payload.interview_details
    if payload.notes is not None:
        app_row.notes = payload.notes
    if payload.resume_document_id is not None:
        app_row.resume_document_id = payload.resume_document_id

    await db.commit()
    await db.refresh(app_row)
    return _serialize_application(app_row)


@router.delete("/applications/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_student_application(
    application_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    app_row = (
        await db.execute(
            select(StudentApplication).where(
                StudentApplication.id == application_id,
                StudentApplication.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if app_row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    await db.delete(app_row)
    await db.commit()


@router.get("/calendar")
async def get_deadline_calendar(
    days_ahead: int = Query(default=60, ge=1, le=365),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    now = datetime.now(UTC)
    horizon = now + timedelta(days=days_ahead)
    events: list[dict] = []

    apps = (
        await db.execute(
            select(StudentApplication).where(
                StudentApplication.user_id == current_user.id,
                StudentApplication.deadline_at.is_not(None),
                StudentApplication.deadline_at >= now - timedelta(days=1),
                StudentApplication.deadline_at <= horizon,
            )
        )
    ).scalars().all()
    for a in apps:
        events.append(
            {
                "id": f"app-{a.id}",
                "source_type": "application",
                "title": a.title,
                "organization": a.organization_name,
                "status": a.status,
                "deadline_at": a.deadline_at.isoformat() if a.deadline_at else None,
                "url": a.application_url,
            }
        )

    saved = (
        await db.execute(
            select(Opportunity)
            .join(SavedOpportunity, SavedOpportunity.opportunity_id == Opportunity.id)
            .where(
                SavedOpportunity.user_id == current_user.id,
                Opportunity.submission_deadline.is_not(None),
                Opportunity.submission_deadline >= now - timedelta(days=1),
                Opportunity.submission_deadline <= horizon,
            )
        )
    ).scalars().all()
    for o in saved:
        events.append(
            {
                "id": f"saved-{o.id}",
                "source_type": "saved_opportunity",
                "title": o.title,
                "organization": o.issuing_authority,
                "status": o.category,
                "deadline_at": o.submission_deadline.isoformat() if o.submission_deadline else None,
                "url": o.official_apply_url or o.original_url,
            }
        )

    events.sort(key=lambda e: e["deadline_at"] or "")
    return events


@router.post("/notifications/generate-reminders")
async def generate_deadline_reminders(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    prefs = (
        await db.execute(select(CareerPreference).where(CareerPreference.user_id == current_user.id))
    ).scalar_one_or_none()
    lead_days = prefs.deadline_alert_days if prefs else 3
    now = datetime.now(UTC)
    cutoff = now + timedelta(days=lead_days)

    upcoming_apps = (
        await db.execute(
            select(StudentApplication).where(
                StudentApplication.user_id == current_user.id,
                StudentApplication.deadline_at.is_not(None),
                StudentApplication.deadline_at >= now,
                StudentApplication.deadline_at <= cutoff,
            )
        )
    ).scalars().all()

    created = 0
    for app_row in upcoming_apps:
        existing = (
            await db.execute(
                select(Notification).where(
                    Notification.user_id == current_user.id,
                    Notification.entity_type == "student_application",
                    Notification.entity_id == str(app_row.id),
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            db.add(
                Notification(
                    user_id=current_user.id,
                    opportunity_id=app_row.opportunity_id,
                    notification_type="deadline_reminder",
                    channel="in_app",
                    title=f"Deadline approaching: {app_row.title}",
                    message=f"{app_row.organization_name} deadline is on {app_row.deadline_at.strftime('%Y-%m-%d %H:%M UTC')}.",
                    entity_type="student_application",
                    entity_id=str(app_row.id),
                )
            )
            created += 1
    await db.commit()
    return {"reminders_created": created}


@router.post("/notifications/read-all")
async def mark_all_student_notifications_read(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    res = await db.execute(
        update(Notification)
        .where(Notification.user_id == current_user.id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    await db.commit()
    return {"marked_read": int(res.rowcount or 0)}


@router.get("/teams")
async def list_student_teams(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    teams = (
        await db.execute(
            select(StudentTeam)
            .join(TeamMember, TeamMember.team_id == StudentTeam.id)
            .where(TeamMember.user_id == current_user.id)
            .order_by(StudentTeam.created_at.desc())
        )
    ).scalars().all()

    result: list[dict] = []
    for team in teams:
        members_rows = (
            await db.execute(
                select(TeamMember, User)
                .join(User, User.id == TeamMember.user_id)
                .where(TeamMember.team_id == team.id)
            )
        ).all()
        result.append(
            {
                "id": str(team.id),
                "name": team.name,
                "leader_user_id": str(team.leader_user_id),
                "opportunity_id": str(team.opportunity_id) if team.opportunity_id else None,
                "project_idea": team.project_idea,
                "max_members": team.max_members,
                "status": team.status,
                "members": [
                    {
                        "user_id": str(u.id),
                        "full_name": u.full_name,
                        "email": u.email,
                        "role": tm.role,
                    }
                    for tm, u in members_rows
                ],
                "created_at": team.created_at.isoformat(),
            }
        )
    return result


@router.post("/teams", status_code=status.HTTP_201_CREATED)
async def create_student_team(
    payload: TeamCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    team = StudentTeam(
        name=payload.name.strip(),
        leader_user_id=current_user.id,
        opportunity_id=payload.opportunity_id,
        project_idea=payload.project_idea.strip() if payload.project_idea else None,
        max_members=payload.max_members,
    )
    db.add(team)
    await db.flush()
    db.add(TeamMember(team_id=team.id, user_id=current_user.id, role="leader"))
    await db.commit()
    return {
        "id": str(team.id),
        "name": team.name,
        "leader_user_id": str(team.leader_user_id),
        "project_idea": team.project_idea,
        "max_members": team.max_members,
        "status": team.status,
        "members": [
            {
                "user_id": str(current_user.id),
                "full_name": current_user.full_name,
                "email": current_user.email,
                "role": "leader",
            }
        ],
    }


@router.post("/teams/{team_id}/members", status_code=status.HTTP_201_CREATED)
async def add_team_member(
    team_id: uuid.UUID,
    payload: TeamMemberAddRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    team = (
        await db.execute(select(StudentTeam).where(StudentTeam.id == team_id))
    ).scalar_one_or_none()
    if team is None or team.leader_user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only team leaders can add members",
        )
    target_user = (
        await db.execute(select(User).where(User.email == payload.email.strip().lower()))
    ).scalar_one_or_none()
    if target_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student account not found")
    existing = (
        await db.execute(
            select(TeamMember).where(
                TeamMember.team_id == team_id,
                TeamMember.user_id == target_user.id,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(TeamMember(team_id=team_id, user_id=target_user.id, role=payload.role.strip()))
        await db.commit()
    return {"added": True, "user_id": str(target_user.id), "email": target_user.email}
