import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db_session
from app.models.integrations import Institution, InstitutionDepartment, InstitutionMember
from app.models.radar import Opportunity
from app.models.student import AcademicProfile, StudentProfile, StudentSkill
from app.models.student_platform import StudentApplication
from app.models.user import User, UserRole

router = APIRouter(prefix="/college", tags=["college-intelligence"])


class InstitutionCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=240)
    code: str = Field(min_length=2, max_length=64)
    domain: str | None = None
    city: str | None = None
    state: str | None = None
    departments: list[str] = Field(default_factory=lambda: ["CSE", "ECE", "IT", "Mechanical"])


class InstitutionMemberImportRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    role: str = Field(default="student", pattern="^(student|faculty|coordinator|placement_officer|institution_admin)$")
    department_name: str | None = None


@router.post("/institutions", status_code=status.HTTP_201_CREATED)
async def create_institution(
    payload: InstitutionCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    existing = (
        await db.execute(select(Institution).where(Institution.code == payload.code.strip().upper()))
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Institution code already exists")

    inst = Institution(
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        domain=payload.domain,
        city=payload.city,
        state=payload.state,
    )
    db.add(inst)
    await db.flush()
    for dept in payload.departments:
        db.add(InstitutionDepartment(institution_id=inst.id, name=dept, code=dept[:16].upper()))
    db.add(InstitutionMember(institution_id=inst.id, user_id=current_user.id, role="institution_admin"))
    await db.commit()
    return {"id": str(inst.id), "name": inst.name, "code": inst.code}


@router.get("/dashboard")
async def get_college_dashboard(
    department: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    membership = (
        await db.execute(select(InstitutionMember).where(InstitutionMember.user_id == current_user.id))
    ).scalar_one_or_none()
    if membership is None and current_user.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Institutional role or membership required",
        )
    if membership is not None and membership.role == "student" and current_user.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authorized institutional staff access required for aggregate dashboard",
        )

    inst = None
    if membership:
        inst = (
            await db.execute(select(Institution).where(Institution.id == membership.institution_id))
        ).scalar_one_or_none()

    members_stmt = select(InstitutionMember).where(InstitutionMember.student_consent_shared.is_(True))
    if inst is not None:
        members_stmt = members_stmt.where(InstitutionMember.institution_id == inst.id)
    if department:
        members_stmt = members_stmt.where(InstitutionMember.department_name == department)

    members = (await db.execute(members_stmt)).scalars().all()
    user_ids = [m.user_id for m in members]

    avg_completeness = 0
    apps_count = 0
    top_skills: list[dict] = []

    if user_ids:
        profiles = (
            await db.execute(select(StudentProfile).where(StudentProfile.user_id.in_(user_ids)))
        ).scalars().all()
        if profiles:
            avg_completeness = round(sum(p.completeness_score for p in profiles) / len(profiles))
        apps_count = int(
            (
                await db.execute(
                    select(func.count(StudentApplication.id)).where(StudentApplication.user_id.in_(user_ids))
                )
            ).scalar_one()
            or 0
        )
        skill_rows = (
            await db.execute(
                select(StudentSkill.name, func.count(StudentSkill.id))
                .where(StudentSkill.user_id.in_(user_ids))
                .group_by(StudentSkill.name)
                .order_by(func.count(StudentSkill.id).desc())
                .limit(8)
            )
        ).all()
        top_skills = [{"skill": name, "count": int(cnt)} for name, cnt in skill_rows]

    opps_count = int((await db.execute(select(func.count(Opportunity.id)))).scalar_one() or 0)
    dept_counts: dict[str, int] = {}
    for m in members:
        d = m.department_name or "General"
        dept_counts[d] = dept_counts.get(d, 0) + 1

    return {
        "institution": {"id": str(inst.id), "name": inst.name, "code": inst.code} if inst else None,
        "aggregated_metrics": {
            "registered_students": len(user_ids),
            "avg_profile_completeness": avg_completeness,
            "applications_submitted": apps_count,
            "opportunities_available": opps_count,
        },
        "department_breakdown": [{"department": k, "students": v} for k, v in dept_counts.items()],
        "top_skills": top_skills,
    }


@router.post("/institutions/{institution_id}/members")
async def add_institution_member(
    institution_id: uuid.UUID,
    payload: InstitutionMemberImportRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    caller = (
        await db.execute(
            select(InstitutionMember).where(
                InstitutionMember.institution_id == institution_id,
                InstitutionMember.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if (caller is None or caller.role not in {"institution_admin", "placement_officer"}) and current_user.role != UserRole.ADMIN.value:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Institution admin required")

    target_user = (
        await db.execute(select(User).where(User.email == payload.email.strip().lower()))
    ).scalar_one_or_none()
    if target_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User with that email not found")

    acad = (await db.execute(select(AcademicProfile).where(AcademicProfile.user_id == target_user.id))).scalar_one_or_none()
    dept = payload.department_name or (acad.branch if acad else None)

    member = InstitutionMember(
        institution_id=institution_id,
        user_id=target_user.id,
        role=payload.role,
        department_name=dept,
    )
    db.add(member)
    await db.commit()
    return {"id": str(member.id), "user_email": target_user.email, "role": member.role}
