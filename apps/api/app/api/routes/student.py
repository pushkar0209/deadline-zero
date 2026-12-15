import hashlib
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.db.session import get_db_session
from app.models.bids import Notification
from app.models.radar import Opportunity, OpportunityStatus
from app.models.student import (
    AcademicProfile,
    CareerPreference,
    DocumentType,
    StudentDocument,
    StudentProfile,
    StudentSkill,
)
from app.models.student_platform import (
    ApplicationStatus,
    OpportunityMatch,
    SavedOpportunity,
    StudentApplication,
)
from app.models.user import User
from app.schemas.student import (
    AcademicProfileResponse,
    AcademicProfileUpdate,
    CareerPreferenceResponse,
    CareerPreferenceUpdate,
    StudentDocumentResponse,
    StudentFullProfileResponse,
    StudentOnboardingRequest,
    StudentProfileResponse,
    StudentProfileUpdate,
    StudentSkillCreate,
    StudentSkillResponse,
)
from app.services.audit import record_audit_log
from app.services.object_storage import delete_student_file, read_student_file, store_student_file
from app.services.student_profile import compute_student_completeness

router = APIRouter(prefix="/student", tags=["student"])

ALLOWED_DOC_EXTENSIONS = {".pdf", ".docx", ".png", ".jpg", ".jpeg"}


async def _ensure_student_records(
    db: AsyncSession, user_id: uuid.UUID
) -> tuple[
    StudentProfile,
    AcademicProfile,
    CareerPreference,
    list[StudentSkill],
    list[StudentDocument],
]:
    profile = (
        await db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id))
    ).scalar_one_or_none()
    if profile is None:
        profile = StudentProfile(user_id=user_id)
        db.add(profile)
        await db.flush()

    academic = (
        await db.execute(select(AcademicProfile).where(AcademicProfile.user_id == user_id))
    ).scalar_one_or_none()
    if academic is None:
        academic = AcademicProfile(user_id=user_id)
        db.add(academic)
        await db.flush()

    prefs = (
        await db.execute(select(CareerPreference).where(CareerPreference.user_id == user_id))
    ).scalar_one_or_none()
    if prefs is None:
        prefs = CareerPreference(user_id=user_id)
        db.add(prefs)
        await db.flush()

    skills = list(
        (
            await db.execute(
                select(StudentSkill)
                .where(StudentSkill.user_id == user_id)
                .order_by(StudentSkill.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    documents = list(
        (
            await db.execute(
                select(StudentDocument)
                .where(StudentDocument.user_id == user_id)
                .order_by(StudentDocument.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return profile, academic, prefs, skills, documents


async def _build_full_profile_response(
    db: AsyncSession, user: User
) -> StudentFullProfileResponse:
    profile, academic, prefs, skills, documents = await _ensure_student_records(db, user.id)
    score, missing = compute_student_completeness(
        profile=profile,
        academic=academic,
        skills=skills,
        preferences=prefs,
        documents=documents,
    )
    profile.completeness_score = score
    await db.commit()
    await db.refresh(profile)
    await db.refresh(academic)
    await db.refresh(prefs)

    return StudentFullProfileResponse(
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        completeness_score=score,
        missing_sections=missing,
        profile=StudentProfileResponse.model_validate(profile),
        academic=AcademicProfileResponse.model_validate(academic),
        preferences=CareerPreferenceResponse.model_validate(prefs),
        skills=[StudentSkillResponse.model_validate(s) for s in skills],
        documents=[StudentDocumentResponse.model_validate(d) for d in documents],
    )


@router.get("/dashboard")
async def get_student_dashboard(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    now = datetime.now(UTC)
    seven_days = now + timedelta(days=7)

    profile, academic, prefs, skills, documents = await _ensure_student_records(db, current_user.id)
    score, _ = compute_student_completeness(
        profile=profile,
        academic=academic,
        skills=skills,
        preferences=prefs,
        documents=documents,
    )
    if profile.completeness_score != score:
        profile.completeness_score = score
        await db.commit()

    matching_count = int(
        (
            await db.execute(
                select(func.count(OpportunityMatch.id)).where(
                    OpportunityMatch.user_id == current_user.id,
                    OpportunityMatch.match_score >= 50.0,
                )
            )
        ).scalar_one()
        or 0
    )
    new_opportunities = int(
        (
            await db.execute(
                select(func.count(Opportunity.id)).where(
                    Opportunity.tender_status != OpportunityStatus.CLOSED.value,
                    Opportunity.created_at >= now - timedelta(days=7),
                )
            )
        ).scalar_one()
        or 0
    )
    saved_count = int(
        (
            await db.execute(
                select(func.count(SavedOpportunity.id)).where(
                    SavedOpportunity.user_id == current_user.id
                )
            )
        ).scalar_one()
        or 0
    )
    submitted_count = int(
        (
            await db.execute(
                select(func.count(StudentApplication.id)).where(
                    StudentApplication.user_id == current_user.id,
                    StudentApplication.status.in_(
                        [
                            ApplicationStatus.APPLIED.value,
                            ApplicationStatus.ASSESSMENT_PENDING.value,
                            ApplicationStatus.INTERVIEW_SCHEDULED.value,
                            ApplicationStatus.SELECTED.value,
                        ]
                    ),
                )
            )
        ).scalar_one()
        or 0
    )
    upcoming_deadlines = int(
        (
            await db.execute(
                select(func.count(StudentApplication.id)).where(
                    StudentApplication.user_id == current_user.id,
                    StudentApplication.deadline_at.is_not(None),
                    StudentApplication.deadline_at >= now,
                    StudentApplication.deadline_at <= seven_days,
                )
            )
        ).scalar_one()
        or 0
    )
    certs_count = sum(1 for d in documents if d.doc_type == DocumentType.CERTIFICATE.value)
    unread_notifications = int(
        (
            await db.execute(
                select(func.count(Notification.id)).where(
                    Notification.user_id == current_user.id,
                    Notification.is_read.is_(False),
                )
            )
        ).scalar_one()
        or 0
    )

    return {
        "user": {
            "id": str(current_user.id),
            "full_name": current_user.full_name,
            "email": current_user.email,
            "role": current_user.role,
        },
        "onboarding_completed": bool(profile.onboarding_completed),
        "profile_completeness": score,
        "metrics": {
            "matching_opportunities": matching_count,
            "new_opportunities": new_opportunities,
            "saved_opportunities": saved_count,
            "applications_submitted": submitted_count,
            "upcoming_deadlines": upcoming_deadlines,
            "registered_hackathons": 0,
            "active_internships": 0,
            "completed_certifications": certs_count,
            "skills_count": len(skills),
            "unread_notifications": unread_notifications,
        },
        "academic_summary": {
            "college_name": academic.college_name,
            "degree": academic.degree,
            "branch": academic.branch,
            "current_year": academic.current_year,
            "graduation_year": academic.graduation_year,
        },
        "interests": prefs.interests,
    }


@router.get("/profile", response_model=StudentFullProfileResponse)
async def get_student_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> StudentFullProfileResponse:
    return await _build_full_profile_response(db, current_user)


@router.put("/profile", response_model=StudentFullProfileResponse)
async def update_student_profile(
    payload: StudentProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> StudentFullProfileResponse:
    profile, _, _, _, _ = await _ensure_student_records(db, current_user.id)
    profile.headline = payload.headline.strip() if payload.headline else None
    profile.bio = payload.bio.strip() if payload.bio else None
    profile.current_location = (
        payload.current_location.strip() if payload.current_location else None
    )
    profile.preferred_locations = [loc.strip() for loc in payload.preferred_locations if loc.strip()]
    profile.github_url = payload.github_url.strip() if payload.github_url else None
    profile.linkedin_url = payload.linkedin_url.strip() if payload.linkedin_url else None
    profile.portfolio_url = payload.portfolio_url.strip() if payload.portfolio_url else None
    if payload.onboarding_completed is not None:
        profile.onboarding_completed = payload.onboarding_completed

    await record_audit_log(
        db,
        action="student.profile_updated",
        actor_user_id=current_user.id,
        target_type="student_profile",
        target_id=str(profile.id),
    )
    return await _build_full_profile_response(db, current_user)


@router.put("/academic", response_model=StudentFullProfileResponse)
async def update_academic_profile(
    payload: AcademicProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> StudentFullProfileResponse:
    _, academic, _, _, _ = await _ensure_student_records(db, current_user.id)
    academic.college_name = payload.college_name.strip() if payload.college_name else None
    academic.university = payload.university.strip() if payload.university else None
    academic.degree = payload.degree.strip() if payload.degree else None
    academic.branch = payload.branch.strip() if payload.branch else None
    academic.current_year = payload.current_year
    academic.current_semester = payload.current_semester
    academic.graduation_year = payload.graduation_year
    academic.cgpa_or_percentage = payload.cgpa_or_percentage
    academic.grading_scale = payload.grading_scale.strip()
    academic.active_backlogs = payload.active_backlogs

    await record_audit_log(
        db,
        action="student.academic_updated",
        actor_user_id=current_user.id,
        target_type="academic_profile",
        target_id=str(academic.id),
    )
    return await _build_full_profile_response(db, current_user)


@router.put("/preferences", response_model=StudentFullProfileResponse)
async def update_career_preferences(
    payload: CareerPreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> StudentFullProfileResponse:
    _, _, prefs, _, _ = await _ensure_student_records(db, current_user.id)
    prefs.interests = [i.strip() for i in payload.interests if i.strip()]
    prefs.preferred_opportunity_types = [
        t.strip() for t in payload.preferred_opportunity_types if t.strip()
    ]
    prefs.preferred_work_modes = [m.strip() for m in payload.preferred_work_modes if m.strip()]
    prefs.min_stipend_inr = payload.min_stipend_inr
    prefs.open_to_relocation = payload.open_to_relocation
    prefs.notification_daily_digest = payload.notification_daily_digest
    prefs.notification_weekly_summary = payload.notification_weekly_summary
    prefs.deadline_alert_days = payload.deadline_alert_days

    await record_audit_log(
        db,
        action="student.preferences_updated",
        actor_user_id=current_user.id,
        target_type="career_preference",
        target_id=str(prefs.id),
    )
    return await _build_full_profile_response(db, current_user)


@router.post("/onboarding", response_model=StudentFullProfileResponse)
async def complete_student_onboarding(
    payload: StudentOnboardingRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> StudentFullProfileResponse:
    profile, academic, prefs, existing_skills, _ = await _ensure_student_records(
        db, current_user.id
    )

    profile.headline = payload.profile.headline.strip() if payload.profile.headline else None
    profile.bio = payload.profile.bio.strip() if payload.profile.bio else None
    profile.current_location = (
        payload.profile.current_location.strip() if payload.profile.current_location else None
    )
    profile.preferred_locations = [
        loc.strip() for loc in payload.profile.preferred_locations if loc.strip()
    ]
    profile.github_url = payload.profile.github_url.strip() if payload.profile.github_url else None
    profile.linkedin_url = (
        payload.profile.linkedin_url.strip() if payload.profile.linkedin_url else None
    )
    profile.portfolio_url = (
        payload.profile.portfolio_url.strip() if payload.profile.portfolio_url else None
    )
    profile.onboarding_completed = True

    academic.college_name = (
        payload.academic.college_name.strip() if payload.academic.college_name else None
    )
    academic.university = payload.academic.university.strip() if payload.academic.university else None
    academic.degree = payload.academic.degree.strip() if payload.academic.degree else None
    academic.branch = payload.academic.branch.strip() if payload.academic.branch else None
    academic.current_year = payload.academic.current_year
    academic.current_semester = payload.academic.current_semester
    academic.graduation_year = payload.academic.graduation_year
    academic.cgpa_or_percentage = payload.academic.cgpa_or_percentage
    academic.grading_scale = payload.academic.grading_scale.strip()
    academic.active_backlogs = payload.academic.active_backlogs

    prefs.interests = [i.strip() for i in payload.preferences.interests if i.strip()]
    prefs.preferred_opportunity_types = [
        t.strip() for t in payload.preferences.preferred_opportunity_types if t.strip()
    ]
    prefs.preferred_work_modes = [
        m.strip() for m in payload.preferences.preferred_work_modes if m.strip()
    ]
    prefs.min_stipend_inr = payload.preferences.min_stipend_inr
    prefs.open_to_relocation = payload.preferences.open_to_relocation
    prefs.notification_daily_digest = payload.preferences.notification_daily_digest
    prefs.notification_weekly_summary = payload.preferences.notification_weekly_summary
    prefs.deadline_alert_days = payload.preferences.deadline_alert_days

    existing_names = {s.name.lower() for s in existing_skills}
    for skill in payload.skills:
        clean_name = skill.name.strip()
        if clean_name and clean_name.lower() not in existing_names:
            db.add(
                StudentSkill(
                    user_id=current_user.id,
                    name=clean_name,
                    category=skill.category.value,
                    proficiency=skill.proficiency.strip(),
                    years_experience=skill.years_experience,
                )
            )
            existing_names.add(clean_name.lower())

    await db.flush()
    await record_audit_log(
        db,
        action="student.onboarding_completed",
        actor_user_id=current_user.id,
        target_type="student_profile",
        target_id=str(profile.id),
    )
    return await _build_full_profile_response(db, current_user)


@router.post(
    "/skills",
    response_model=StudentSkillResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_student_skill(
    payload: StudentSkillCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> StudentSkillResponse:
    clean_name = payload.name.strip()
    existing = (
        await db.execute(
            select(StudentSkill).where(
                StudentSkill.user_id == current_user.id,
                func.lower(StudentSkill.name) == clean_name.lower(),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Skill '{clean_name}' already exists in your profile",
        )
    skill = StudentSkill(
        user_id=current_user.id,
        name=clean_name,
        category=payload.category.value,
        proficiency=payload.proficiency.strip(),
        years_experience=payload.years_experience,
    )
    db.add(skill)
    await db.flush()
    await _build_full_profile_response(db, current_user)
    await db.refresh(skill)
    return StudentSkillResponse.model_validate(skill)


@router.delete("/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_student_skill(
    skill_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    skill = (
        await db.execute(
            select(StudentSkill).where(
                StudentSkill.id == skill_id,
                StudentSkill.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if skill is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found")
    await db.delete(skill)
    await db.flush()
    await _build_full_profile_response(db, current_user)


@router.post(
    "/documents",
    response_model=StudentDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_student_document(
    file: UploadFile = File(...),
    title: str = Form(...),
    doc_type: DocumentType = Form(default=DocumentType.RESUME),
    is_primary: bool = Form(default=False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> StudentDocumentResponse:
    filename = file.filename or "document.pdf"
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_DOC_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_DOC_EXTENSIONS))}",
        )
    content = await file.read()
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty"
        )
    if len(content) > settings.max_tender_pdf_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document exceeds 20 MB upload limit",
        )

    doc_id = uuid.uuid4()
    content_type = file.content_type or "application/octet-stream"
    provider, storage_path, object_key = await store_student_file(
        user_id=str(current_user.id),
        doc_id=str(doc_id),
        ext=ext,
        content=content,
        content_type=content_type,
    )

    doc = StudentDocument(
        id=doc_id,
        user_id=current_user.id,
        doc_type=doc_type.value,
        title=title.strip() or Path(filename).stem,
        original_filename=filename,
        storage_path=storage_path,
        storage_provider=provider,
        object_key=object_key,
        file_hash=hashlib.sha256(content).hexdigest(),
        file_size_bytes=len(content),
        content_type=content_type,
        is_primary=is_primary,
    )
    db.add(doc)
    await db.flush()
    await record_audit_log(
        db,
        action="student.document_uploaded",
        actor_user_id=current_user.id,
        target_type="student_document",
        target_id=str(doc.id),
        details={"doc_type": doc.doc_type, "filename": filename},
    )
    await _build_full_profile_response(db, current_user)
    await db.refresh(doc)
    return StudentDocumentResponse.model_validate(doc)


@router.get("/documents/{doc_id}/download")
async def download_student_document(
    doc_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> Response:
    doc = (
        await db.execute(
            select(StudentDocument).where(
                StudentDocument.id == doc_id,
                StudentDocument.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    data = await read_student_file(
        storage_provider=doc.storage_provider,
        storage_path=doc.storage_path,
        object_key=doc.object_key,
    )
    if data is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Stored document file is missing"
        )
    filename = doc.original_filename or "document"
    return Response(
        content=data,
        media_type=doc.content_type or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/documents/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_student_document(
    doc_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    doc = (
        await db.execute(
            select(StudentDocument).where(
                StudentDocument.id == doc_id,
                StudentDocument.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    await delete_student_file(
        storage_provider=doc.storage_provider,
        storage_path=doc.storage_path,
        object_key=doc.object_key,
    )
    await db.delete(doc)
    await db.flush()
    await _build_full_profile_response(db, current_user)


@router.get("/notifications")
async def list_student_notifications(
    unread_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    stmt = select(Notification).where(Notification.user_id == current_user.id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    stmt = stmt.order_by(Notification.created_at.desc()).limit(50)
    rows = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(n.id),
            "notification_type": n.notification_type,
            "channel": n.channel,
            "title": n.title,
            "message": n.message,
            "opportunity_id": str(n.opportunity_id) if n.opportunity_id else None,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in rows
    ]


@router.patch("/notifications/{notification_id}/read")
async def mark_student_notification_read(
    notification_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    notif = (
        await db.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if notif is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    notif.is_read = True
    await db.commit()
    return {"id": str(notif.id), "is_read": True}
