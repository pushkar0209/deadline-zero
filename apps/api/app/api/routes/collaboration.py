import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db_session
from app.models.integrations import (
    ModerationReport,
    StudentVisibilityProfile,
    TeamInvitation,
    TeamTask,
)
from app.models.student import AcademicProfile, StudentSkill
from app.models.student_platform import StudentTeam, TeamMember
from app.models.user import User

router = APIRouter(prefix="/student/collaboration", tags=["collaboration"])


class VisibilityUpdateRequest(BaseModel):
    is_discoverable: bool = True
    looking_for_team: bool = True
    preferred_roles: list[str] = Field(default_factory=list)
    availability_note: str | None = Field(default=None, max_length=240)


class TeamInviteCreateRequest(BaseModel):
    team_id: uuid.UUID
    invitee_user_id: uuid.UUID
    role: str = Field(default="member", max_length=64)
    message: str | None = None


class TeamTaskCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=240)


class ModerationReportRequest(BaseModel):
    reported_user_id: uuid.UUID
    reason: str = Field(min_length=3, max_length=1000)
    action_type: str = Field(default="report", pattern="^(report|block)$")


@router.put("/visibility")
async def update_visibility_profile(
    payload: VisibilityUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    row = (
        await db.execute(
            select(StudentVisibilityProfile).where(StudentVisibilityProfile.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    if row is None:
        row = StudentVisibilityProfile(user_id=current_user.id, **payload.model_dump())
        db.add(row)
    else:
        for k, v in payload.model_dump().items():
            setattr(row, k, v)
    await db.commit()
    return {
        "is_discoverable": row.is_discoverable,
        "looking_for_team": row.looking_for_team,
        "preferred_roles": row.preferred_roles,
        "availability_note": row.availability_note,
    }


@router.get("/teammates")
async def discover_teammates(
    skill: str | None = Query(default=None),
    branch: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    vis_rows = (
        await db.execute(
            select(StudentVisibilityProfile).where(
                StudentVisibilityProfile.is_discoverable.is_(True),
                StudentVisibilityProfile.user_id != current_user.id,
            )
        )
    ).scalars().all()
    results: list[dict] = []
    for v in vis_rows:
        user = (await db.execute(select(User).where(User.id == v.user_id))).scalar_one_or_none()
        if user is None:
            continue
        acad = (
            await db.execute(select(AcademicProfile).where(AcademicProfile.user_id == v.user_id))
        ).scalar_one_or_none()
        skills = [
            s.name
            for s in (await db.execute(select(StudentSkill).where(StudentSkill.user_id == v.user_id))).scalars().all()
        ]
        if skill and not any(skill.lower() in s.lower() for s in skills):
            continue
        if branch and not (acad and acad.branch and branch.lower() in acad.branch.lower()):
            continue
        results.append(
            {
                "user_id": str(user.id),
                "full_name": user.full_name,
                "college_name": acad.college_name if acad else None,
                "degree": acad.degree if acad else None,
                "branch": acad.branch if acad else None,
                "skills": skills,
                "preferred_roles": v.preferred_roles,
                "availability_note": v.availability_note,
            }
        )
    return results


@router.post("/invitations", status_code=status.HTTP_201_CREATED)
async def send_team_invitation(
    payload: TeamInviteCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    team = (
        await db.execute(select(StudentTeam).where(StudentTeam.id == payload.team_id))
    ).scalar_one_or_none()
    if team is None or team.leader_user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only team leader can invite")
    inv = TeamInvitation(
        team_id=payload.team_id,
        inviter_user_id=current_user.id,
        invitee_user_id=payload.invitee_user_id,
        role=payload.role,
        message=payload.message,
    )
    db.add(inv)
    await db.commit()
    await db.refresh(inv)
    return {"id": str(inv.id), "status": inv.status}


@router.get("/invitations")
async def list_my_invitations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    rows = (
        await db.execute(
            select(TeamInvitation).where(TeamInvitation.invitee_user_id == current_user.id)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "team_id": str(r.team_id),
            "role": r.role,
            "message": r.message,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.patch("/invitations/{invitation_id}")
async def respond_team_invitation(
    invitation_id: uuid.UUID,
    decision: str = Query(..., pattern="^(accepted|rejected)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    inv = (
        await db.execute(
            select(TeamInvitation).where(
                TeamInvitation.id == invitation_id, TeamInvitation.invitee_user_id == current_user.id
            )
        )
    ).scalar_one_or_none()
    if inv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found")
    inv.status = decision
    if decision == "accepted":
        existing = (
            await db.execute(
                select(TeamMember).where(
                    TeamMember.team_id == inv.team_id, TeamMember.user_id == current_user.id
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            db.add(TeamMember(team_id=inv.team_id, user_id=current_user.id, role=inv.role))
    await db.commit()
    return {"id": str(inv.id), "status": inv.status}


@router.get("/teams/{team_id}/tasks")
async def list_team_tasks(
    team_id: uuid.UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    rows = (
        await db.execute(select(TeamTask).where(TeamTask.team_id == team_id).order_by(TeamTask.created_at.asc()))
    ).scalars().all()
    return [{"id": str(t.id), "title": t.title, "status": t.status} for t in rows]


@router.post("/teams/{team_id}/tasks", status_code=status.HTTP_201_CREATED)
async def create_team_task(
    team_id: uuid.UUID,
    payload: TeamTaskCreateRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    task = TeamTask(team_id=team_id, title=payload.title.strip())
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return {"id": str(task.id), "title": task.title, "status": task.status}


@router.patch("/tasks/{task_id}")
async def update_team_task_status(
    task_id: uuid.UUID,
    status_value: str = Query(..., pattern="^(todo|in_progress|done)$"),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    task = (await db.execute(select(TeamTask).where(TeamTask.id == task_id))).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    task.status = status_value
    await db.commit()
    return {"id": str(task.id), "status": task.status}


@router.post("/report", status_code=status.HTTP_201_CREATED)
async def submit_moderation_report(
    payload: ModerationReportRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    rep = ModerationReport(
        reporter_user_id=current_user.id,
        reported_user_id=payload.reported_user_id,
        reason=payload.reason.strip(),
        action_type=payload.action_type,
    )
    db.add(rep)
    await db.commit()
    return {"id": str(rep.id), "status": rep.status}
