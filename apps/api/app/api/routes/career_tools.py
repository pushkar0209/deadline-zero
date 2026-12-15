import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.db.session import get_db_session
from app.models.radar import Opportunity, OpportunityStatus, OpportunityVerificationStatus
from app.models.student import AcademicProfile, CareerPreference, StudentProfile, StudentSkill
from app.models.student_platform import (
    AIConversation,
    OpportunitySkill,
    ResumeAnalysis,
    StudentApplication,
)
from app.models.user import User
from app.services.ai_assistant import answer_student_career_question_ai
from app.services.resume_intelligence import analyze_resume_content_ai, extract_resume_text

router = APIRouter(prefix="/student", tags=["career-tools"])


class AssistantQuestionRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1500)
    conversation_id: uuid.UUID | None = None


@router.post("/resume/analyze", status_code=status.HTTP_201_CREATED)
async def analyze_uploaded_resume(
    file: UploadFile = File(...),
    target_opportunity_id: uuid.UUID | None = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    filename = file.filename or "resume.pdf"
    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded resume is empty")
    if len(content) > settings.max_tender_pdf_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Resume exceeds 20 MB limit")

    try:
        text = extract_resume_text(filename, content)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if not text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not extract selectable text from the uploaded resume.",
        )

    target_title = None
    target_desc = None
    target_skills: list[str] = []
    if target_opportunity_id is not None:
        opp = (
            await db.execute(select(Opportunity).where(Opportunity.id == target_opportunity_id))
        ).scalar_one_or_none()
        if opp is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target opportunity not found")
        target_title = opp.title
        target_desc = opp.summary
        target_skills = list(
            (
                await db.execute(
                    select(OpportunitySkill.skill_name).where(
                        OpportunitySkill.opportunity_id == opp.id
                    )
                )
            )
            .scalars()
            .all()
        )

    report = await analyze_resume_content_ai(
        text=text,
        target_title=target_title,
        target_description=target_desc,
        target_skills=target_skills,
    )
    analysis = ResumeAnalysis(
        user_id=current_user.id,
        target_opportunity_id=target_opportunity_id,
        extracted_text=text[:20000],
        extracted_skills=report["extracted_skills"],
        extracted_education=report["extracted_education"],
        extracted_projects=report["extracted_projects"],
        extracted_experience=report["extracted_experience"],
        extracted_certifications=report["extracted_certifications"],
        completeness_score=report["completeness_score"],
        ats_feedback=report["ats_feedback"],
        missing_keywords=report["missing_keywords"],
        improvement_checklist=report["improvement_checklist"],
    )
    db.add(analysis)
    await db.commit()
    await db.refresh(analysis)
    return {
        "id": str(analysis.id),
        "target_opportunity_id": str(target_opportunity_id) if target_opportunity_id else None,
        "completeness_score": analysis.completeness_score,
        "extracted_skills": analysis.extracted_skills,
        "extracted_education": analysis.extracted_education,
        "extracted_projects": analysis.extracted_projects,
        "extracted_experience": analysis.extracted_experience,
        "extracted_certifications": analysis.extracted_certifications,
        "ats_feedback": analysis.ats_feedback,
        "missing_keywords": analysis.missing_keywords,
        "improvement_checklist": analysis.improvement_checklist,
        "created_at": analysis.created_at.isoformat(),
    }


@router.get("/resume/analyses")
async def list_resume_analyses(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    rows = (
        await db.execute(
            select(ResumeAnalysis)
            .where(ResumeAnalysis.user_id == current_user.id)
            .order_by(ResumeAnalysis.created_at.desc())
            .limit(20)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "completeness_score": r.completeness_score,
            "extracted_skills": r.extracted_skills,
            "missing_keywords": r.missing_keywords,
            "ats_feedback": r.ats_feedback,
            "improvement_checklist": r.improvement_checklist,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/assistant/ask")
async def ask_ai_career_assistant(
    payload: AssistantQuestionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    profile = (
        await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
    ).scalar_one_or_none()
    academic = (
        await db.execute(select(AcademicProfile).where(AcademicProfile.user_id == current_user.id))
    ).scalar_one_or_none()
    prefs = (
        await db.execute(select(CareerPreference).where(CareerPreference.user_id == current_user.id))
    ).scalar_one_or_none()
    skills = list(
        (await db.execute(select(StudentSkill).where(StudentSkill.user_id == current_user.id)))
        .scalars()
        .all()
    )
    opps = list(
        (
            await db.execute(
                select(Opportunity)
                .where(
                    Opportunity.verification_status != OpportunityVerificationStatus.REMOVED.value,
                    Opportunity.tender_status != OpportunityStatus.CLOSED.value,
                )
                .order_by(Opportunity.created_at.desc())
                .limit(50)
            )
        )
        .scalars()
        .all()
    )
    apps = list(
        (
            await db.execute(
                select(StudentApplication).where(StudentApplication.user_id == current_user.id)
            )
        )
        .scalars()
        .all()
    )

    convo = None
    if payload.conversation_id is not None:
        convo = (
            await db.execute(
                select(AIConversation).where(
                    AIConversation.id == payload.conversation_id,
                    AIConversation.user_id == current_user.id,
                )
            )
        ).scalar_one_or_none()

    reply = await answer_student_career_question_ai(
        question=payload.question,
        profile=profile,
        academic=academic,
        skills=skills,
        preferences=prefs,
        opportunities=opps,
        applications=apps,
        history=list(convo.messages or []) if convo else None,
    )

    if convo is None:
        convo = AIConversation(
            user_id=current_user.id,
            title=payload.question.strip()[:80],
            messages=[],
        )
        db.add(convo)

    updated_msgs = list(convo.messages or [])
    updated_msgs.append({"role": "user", "content": payload.question.strip()})
    updated_msgs.append(
        {
            "role": "assistant",
            "content": reply["answer"],
            "source_links": reply["source_links"],
        }
    )
    convo.messages = updated_msgs
    await db.commit()
    await db.refresh(convo)

    return {
        "conversation_id": str(convo.id),
        "answer": reply["answer"],
        "source_links": reply["source_links"],
        "messages": convo.messages,
    }
