import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db_session
from app.models.integrations import (
    CareerRoadmap,
    GitHubSkillEvidence,
    InterviewSession,
    SkillGapAnalysis,
)
from app.models.student import StudentSkill
from app.models.user import User
from app.services.career_intelligence_v2 import (
    generate_interview_questions,
    generate_learning_roadmap,
    generate_skill_gap_report,
)

router = APIRouter(prefix="/student/career", tags=["advanced-career-intelligence"])


class SkillGapRequest(BaseModel):
    target_role: str = Field(min_length=2, max_length=160)


class RoadmapCreateRequest(BaseModel):
    target_role: str = Field(min_length=2, max_length=160)
    weekly_hours: int = Field(default=10, ge=2, le=60)
    duration_weeks: int = Field(default=6, ge=2, le=16)


class InterviewStartRequest(BaseModel):
    target_role: str = Field(min_length=2, max_length=160)
    session_type: str = Field(default="technical", pattern="^(technical|hr|resume)$")


class InterviewSubmitRequest(BaseModel):
    answers: list[dict]


async def _collect_combined_skills(db: AsyncSession, user_id) -> list[str]:
    declared = [
        s.name
        for s in (await db.execute(select(StudentSkill).where(StudentSkill.user_id == user_id))).scalars().all()
    ]
    gh = [
        e.skill_name
        for e in (await db.execute(select(GitHubSkillEvidence).where(GitHubSkillEvidence.user_id == user_id))).scalars().all()
    ]
    seen: set[str] = set()
    combined: list[str] = []
    for name in declared + gh:
        if name.lower() not in seen:
            seen.add(name.lower())
            combined.append(name)
    return combined


@router.post("/skill-gap", status_code=status.HTTP_201_CREATED)
async def create_skill_gap(
    payload: SkillGapRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    skills = await _collect_combined_skills(db, current_user.id)
    report = await generate_skill_gap_report(
        db,
        user_id=current_user.id,
        target_role=payload.target_role.strip(),
        current_skills=skills,
    )
    row = SkillGapAnalysis(user_id=current_user.id, **report)
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"id": str(row.id), **report, "created_at": row.created_at.isoformat()}


@router.get("/skill-gaps")
async def list_skill_gaps(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    rows = (
        await db.execute(
            select(SkillGapAnalysis)
            .where(SkillGapAnalysis.user_id == current_user.id)
            .order_by(SkillGapAnalysis.created_at.desc())
            .limit(10)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "target_role": r.target_role,
            "current_skills": r.current_skills,
            "required_skills": r.required_skills,
            "missing_skills": r.missing_skills,
            "learning_order": r.learning_order,
            "suggested_projects": r.suggested_projects,
            "readiness_score": r.readiness_score,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/roadmap", status_code=status.HTTP_201_CREATED)
async def create_career_roadmap(
    payload: RoadmapCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    skills = await _collect_combined_skills(db, current_user.id)
    weeks = await generate_learning_roadmap(
        db,
        user_id=current_user.id,
        target_role=payload.target_role.strip(),
        current_skills=skills,
        weekly_hours=payload.weekly_hours,
        duration_weeks=payload.duration_weeks,
    )
    row = CareerRoadmap(
        user_id=current_user.id,
        target_role=payload.target_role.strip(),
        weekly_hours=payload.weekly_hours,
        duration_weeks=payload.duration_weeks,
        weeks=weeks,
        completed_weeks=[],
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {
        "id": str(row.id),
        "target_role": row.target_role,
        "weekly_hours": row.weekly_hours,
        "duration_weeks": row.duration_weeks,
        "weeks": row.weeks,
        "completed_weeks": row.completed_weeks,
        "created_at": row.created_at.isoformat(),
    }


@router.get("/roadmaps")
async def list_career_roadmaps(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    rows = (
        await db.execute(
            select(CareerRoadmap)
            .where(CareerRoadmap.user_id == current_user.id)
            .order_by(CareerRoadmap.created_at.desc())
            .limit(10)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "target_role": r.target_role,
            "weekly_hours": r.weekly_hours,
            "duration_weeks": r.duration_weeks,
            "weeks": r.weeks,
            "completed_weeks": r.completed_weeks,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.patch("/roadmaps/{roadmap_id}/toggle-week")
async def toggle_roadmap_week(
    roadmap_id: uuid.UUID,
    week_number: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    row = (
        await db.execute(
            select(CareerRoadmap).where(
                CareerRoadmap.id == roadmap_id, CareerRoadmap.user_id == current_user.id
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Roadmap not found")
    completed = list(row.completed_weeks or [])
    if week_number in completed:
        completed.remove(week_number)
    else:
        completed.append(week_number)
    row.completed_weeks = sorted(completed)
    await db.commit()
    return {"id": str(row.id), "completed_weeks": row.completed_weeks}


@router.post("/interview/start", status_code=status.HTTP_201_CREATED)
async def start_interview_session(
    payload: InterviewStartRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    skills = await _collect_combined_skills(db, current_user.id)
    questions = await generate_interview_questions(
        db,
        user_id=current_user.id,
        target_role=payload.target_role.strip(),
        session_type=payload.session_type,
        skills=skills,
    )
    row = InterviewSession(
        user_id=current_user.id,
        target_role=payload.target_role.strip(),
        session_type=payload.session_type,
        questions=questions,
        answers=[],
        feedback={},
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {
        "id": str(row.id),
        "target_role": row.target_role,
        "session_type": row.session_type,
        "questions": row.questions,
        "feedback": row.feedback,
    }


@router.post("/interview/{session_id}/submit")
async def submit_interview_answers(
    session_id: uuid.UUID,
    payload: InterviewSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    row = (
        await db.execute(
            select(InterviewSession).where(
                InterviewSession.id == session_id, InterviewSession.user_id == current_user.id
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview session not found")
    row.answers = payload.answers
    answered_count = sum(1 for a in payload.answers if str(a.get("answer") or "").strip())
    avg_len = sum(len(str(a.get("answer") or "")) for a in payload.answers) // max(1, len(payload.answers))
    row.feedback = {
        "answered_count": answered_count,
        "clarity_note": "Strong structured detail" if avg_len >= 80 else "Add concrete metrics, architecture choices, and outcomes (STAR method).",
        "next_steps": [
            "Quantify impact (latency, accuracy, users) in project answers.",
            "Practice 2 timed coding/system-design drills for your target role.",
        ],
    }
    await db.commit()
    return {"id": str(row.id), "feedback": row.feedback}


@router.get("/interviews")
async def list_interview_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    rows = (
        await db.execute(
            select(InterviewSession)
            .where(InterviewSession.user_id == current_user.id)
            .order_by(InterviewSession.created_at.desc())
            .limit(10)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "target_role": r.target_role,
            "session_type": r.session_type,
            "questions": r.questions,
            "feedback": r.feedback,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
