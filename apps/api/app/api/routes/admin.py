import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.db.session import get_db_session
from app.models.audit import AuditLog
from app.models.integrations import OpportunityVerification, SourceSyncLog
from app.models.pipeline_v2 import IngestionError, OpportunityChange, OpportunityDuplicate
from app.models.radar import Opportunity, OpportunityStatus, OpportunityVerificationStatus
from app.models.student_platform import (
    IngestionRun,
    OpportunityEligibility,
    OpportunitySkill,
    OpportunitySource,
    ResumeAnalysis,
    StudentApplication,
)
from app.models.user import User, UserRole
from app.schemas.opportunities import OpportunityCreateRequest
from app.services.audit import record_audit_log
from app.services.opportunity_ingestion import (
    expire_past_opportunities,
    seed_default_official_sources,
    sync_opportunity_source,
)

router = APIRouter(prefix="/admin", tags=["admin"])


class OpportunityAdminUpdateRequest(BaseModel):
    verification_status: OpportunityVerificationStatus | None = None
    tender_status: OpportunityStatus | None = None
    submission_deadline: datetime | None = None
    title: str | None = Field(default=None, max_length=320)
    summary: str | None = None


class OpportunitySourceCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    source_type: str = Field(min_length=2, max_length=64)
    base_url: str = Field(min_length=8, max_length=1000)
    feed_url: str | None = Field(default=None, max_length=1000)
    is_official: bool = True
    robots_checked: bool = True


@router.get("/analytics")
async def get_admin_analytics(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    total_students = int(
        (
            await db.execute(
                select(func.count(User.id)).where(User.role == UserRole.STUDENT.value)
            )
        ).scalar_one()
        or 0
    )
    total_opportunities = int(
        (await db.execute(select(func.count(Opportunity.id)))).scalar_one() or 0
    )
    verified_opportunities = int(
        (
            await db.execute(
                select(func.count(Opportunity.id)).where(
                    Opportunity.verification_status == OpportunityVerificationStatus.VERIFIED.value
                )
            )
        ).scalar_one()
        or 0
    )
    total_applications = int(
        (await db.execute(select(func.count(StudentApplication.id)))).scalar_one() or 0
    )
    total_resume_analyses = int(
        (await db.execute(select(func.count(ResumeAnalysis.id)))).scalar_one() or 0
    )
    return {
        "total_students": total_students,
        "total_opportunities": total_opportunities,
        "verified_opportunities": verified_opportunities,
        "total_applications": total_applications,
        "total_resume_analyses": total_resume_analyses,
    }


@router.post("/opportunities", status_code=status.HTTP_201_CREATED)
async def admin_create_opportunity(
    payload: OpportunityCreateRequest,
    admin_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    opp = Opportunity(
        external_reference=payload.external_reference.strip(),
        title=payload.title.strip(),
        category=payload.category.strip().lower(),
        issuing_authority=payload.issuing_authority.strip(),
        location=payload.location.strip() if payload.location else None,
        state=payload.state.strip() if payload.state else None,
        work_mode=payload.work_mode.value,
        original_url=payload.original_url.strip(),
        official_apply_url=(
            payload.official_apply_url.strip() if payload.official_apply_url else None
        ),
        application_open_at=payload.application_open_at,
        submission_deadline=payload.submission_deadline,
        stipend_min_inr=payload.stipend_min_inr,
        stipend_max_inr=payload.stipend_max_inr,
        prize_amount_inr=payload.prize_amount_inr,
        registration_fee_inr=payload.registration_fee_inr,
        is_open_to_all=payload.is_open_to_all,
        verification_status=payload.verification_status.value,
        is_verified_source=payload.verification_status == OpportunityVerificationStatus.VERIFIED,
        summary=payload.summary,
        metadata_json=payload.metadata_json,
        last_checked_at=datetime.now(UTC),
    )
    db.add(opp)
    await db.flush()

    for sk in payload.skills:
        db.add(
            OpportunitySkill(
                opportunity_id=opp.id,
                skill_name=sk.skill_name.strip(),
                is_mandatory=sk.is_mandatory,
            )
        )
    if payload.eligibility is not None:
        db.add(
            OpportunityEligibility(
                opportunity_id=opp.id,
                eligible_degrees=payload.eligibility.eligible_degrees,
                eligible_branches=payload.eligibility.eligible_branches,
                eligible_years=payload.eligibility.eligible_years,
                eligible_graduation_years=payload.eligibility.eligible_graduation_years,
                eligible_universities=payload.eligibility.eligible_universities,
                eligible_colleges=payload.eligibility.eligible_colleges,
                min_cgpa=payload.eligibility.min_cgpa,
                max_active_backlogs=payload.eligibility.max_active_backlogs,
                experience_required=payload.eligibility.experience_required,
                eligibility_notes=payload.eligibility.eligibility_notes,
            )
        )

    await record_audit_log(
        db,
        action="admin.opportunity_created",
        actor_user_id=admin_user.id,
        target_type="opportunity",
        target_id=str(opp.id),
        details={"title": opp.title, "verification_status": opp.verification_status},
    )
    await db.commit()
    return {"id": str(opp.id), "title": opp.title, "verification_status": opp.verification_status}


@router.patch("/opportunities/{opportunity_id}")
async def admin_update_opportunity(
    opportunity_id: uuid.UUID,
    payload: OpportunityAdminUpdateRequest,
    admin_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    opp = (
        await db.execute(select(Opportunity).where(Opportunity.id == opportunity_id))
    ).scalar_one_or_none()
    if opp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Opportunity not found")

    if payload.verification_status is not None:
        opp.verification_status = payload.verification_status.value
        opp.is_verified_source = (
            payload.verification_status == OpportunityVerificationStatus.VERIFIED
        )
        opp.last_checked_at = datetime.now(UTC)
    if payload.tender_status is not None:
        opp.tender_status = payload.tender_status.value
    if payload.submission_deadline is not None:
        opp.submission_deadline = payload.submission_deadline
    if payload.title is not None:
        opp.title = payload.title.strip()
    if payload.summary is not None:
        opp.summary = payload.summary

    await record_audit_log(
        db,
        action="admin.opportunity_updated",
        actor_user_id=admin_user.id,
        target_type="opportunity",
        target_id=str(opp.id),
        details={"verification_status": opp.verification_status, "status": opp.tender_status},
    )
    await db.commit()
    return {
        "id": str(opp.id),
        "verification_status": opp.verification_status,
        "tender_status": opp.tender_status,
    }


@router.get("/sources")
async def admin_list_sources(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    rows = (
        await db.execute(select(OpportunitySource).order_by(OpportunitySource.created_at.desc()))
    ).scalars().all()
    return [
        {
            "id": str(s.id),
            "name": s.name,
            "source_type": s.source_type,
            "base_url": s.base_url,
            "feed_url": s.feed_url,
            "is_official": s.is_official,
            "is_active": s.is_active,
            "robots_checked": s.robots_checked,
            "last_synced_at": s.last_synced_at.isoformat() if s.last_synced_at else None,
            "last_sync_status": s.last_sync_status,
            "last_error": s.last_error,
        }
        for s in rows
    ]


@router.post("/sources/{source_id}/sync")
async def admin_sync_source(
    source_id: uuid.UUID,
    admin_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    source = (
        await db.execute(select(OpportunitySource).where(OpportunitySource.id == source_id))
    ).scalar_one_or_none()
    if source is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found")

    run = await sync_opportunity_source(db, source, actor_user_id=admin_user.id)
    return {
        "id": str(run.id),
        "source_id": str(run.source_id),
        "status": run.status,
        "fetched_count": run.fetched_count,
        "created_count": run.created_count,
        "updated_count": run.updated_count,
        "expired_count": run.expired_count,
        "error_message": run.error_message,
        "started_at": run.started_at.isoformat(),
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
    }


@router.get("/ingestion-runs")
async def admin_list_ingestion_runs(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    rows = (
        await db.execute(select(IngestionRun).order_by(IngestionRun.started_at.desc()).limit(30))
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "source_id": str(r.source_id),
            "status": r.status,
            "fetched_count": r.fetched_count,
            "created_count": r.created_count,
            "updated_count": r.updated_count,
            "expired_count": r.expired_count,
            "error_message": r.error_message,
            "started_at": r.started_at.isoformat(),
            "finished_at": r.finished_at.isoformat() if r.finished_at else None,
        }
        for r in rows
    ]


@router.post("/expire-opportunities")
async def admin_expire_opportunities(
    admin_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    expired_count = await expire_past_opportunities(db)
    await record_audit_log(
        db,
        action="admin.opportunities_expired",
        actor_user_id=admin_user.id,
        target_type="opportunity",
        target_id="bulk",
        details={"expired_count": expired_count},
    )
    await db.commit()
    return {"expired_count": expired_count}


@router.post("/sources/bootstrap-defaults")
async def admin_bootstrap_default_sources(
    sync_now: bool = True,
    admin_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    await seed_default_official_sources(db)
    sources = (
        await db.execute(select(OpportunitySource).where(OpportunitySource.is_active.is_(True)))
    ).scalars().all()
    runs_summary = []
    if sync_now:
        for src in sources:
            run = await sync_opportunity_source(db, src, actor_user_id=admin_user.id)
            runs_summary.append(
                {
                    "source": src.name,
                    "status": run.status,
                    "fetched": run.fetched_count,
                    "created": run.created_count,
                }
            )
    return {"sources_count": len(sources), "runs": runs_summary}


@router.patch("/sources/{source_id}/toggle")
async def admin_toggle_source(
    source_id: uuid.UUID,
    admin_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    source = (
        await db.execute(select(OpportunitySource).where(OpportunitySource.id == source_id))
    ).scalar_one_or_none()
    if source is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found")
    source.is_active = not source.is_active
    await record_audit_log(
        db,
        action="admin.source_toggled",
        actor_user_id=admin_user.id,
        target_type="opportunity_source",
        target_id=str(source.id),
        details={"is_active": source.is_active},
    )
    await db.commit()
    return {"id": str(source.id), "is_active": source.is_active}


@router.get("/sync-logs")
async def admin_list_sync_logs(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    rows = (
        await db.execute(select(SourceSyncLog).order_by(SourceSyncLog.created_at.desc()).limit(40))
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "source_id": str(r.source_id),
            "level": r.level,
            "message": r.message,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/verification-queue")
async def admin_verification_queue(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    rows = (
        await db.execute(
            select(Opportunity)
            .where(
                Opportunity.verification_status.in_(
                    [
                        OpportunityVerificationStatus.UNVERIFIED.value,
                        OpportunityVerificationStatus.NEEDS_REVIEW.value,
                    ]
                )
            )
            .order_by(Opportunity.created_at.desc())
            .limit(40)
        )
    ).scalars().all()
    return [
        {
            "id": str(o.id),
            "title": o.title,
            "issuing_authority": o.issuing_authority,
            "category": o.category,
            "verification_status": o.verification_status,
            "official_apply_url": o.official_apply_url or o.original_url,
            "created_at": o.created_at.isoformat(),
        }
        for o in rows
    ]


@router.post("/opportunities/{opportunity_id}/verify")
async def admin_verify_opportunity(
    opportunity_id: uuid.UUID,
    new_status: OpportunityVerificationStatus = OpportunityVerificationStatus.VERIFIED,
    notes: str | None = None,
    admin_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    opp = (
        await db.execute(select(Opportunity).where(Opportunity.id == opportunity_id))
    ).scalar_one_or_none()
    if opp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Opportunity not found")
    prev = opp.verification_status
    opp.verification_status = new_status.value
    opp.is_verified_source = new_status == OpportunityVerificationStatus.VERIFIED
    opp.last_checked_at = datetime.now(UTC)
    db.add(
        OpportunityVerification(
            opportunity_id=opp.id,
            reviewer_user_id=admin_user.id,
            previous_status=prev,
            new_status=new_status.value,
            notes=notes,
        )
    )
    await db.commit()
    return {"id": str(opp.id), "verification_status": opp.verification_status}


@router.get("/control-center")
async def admin_control_center(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    sources = (await db.execute(select(OpportunitySource))).scalars().all()
    active_sources = sum(1 for s in sources if s.is_active)
    healthy_sources = sum(1 for s in sources if s.is_active and s.consecutive_failures == 0)
    failed_sources = sum(1 for s in sources if s.consecutive_failures > 0)

    pending_verification = int(
        (
            await db.execute(
                select(func.count(Opportunity.id)).where(
                    Opportunity.verification_status.in_(
                        [
                            OpportunityVerificationStatus.UNVERIFIED.value,
                            OpportunityVerificationStatus.NEEDS_REVIEW.value,
                        ]
                    )
                )
            )
        ).scalar_one()
        or 0
    )
    expired_count = int(
        (
            await db.execute(
                select(func.count(Opportunity.id)).where(
                    Opportunity.verification_status == OpportunityVerificationStatus.EXPIRED.value
                )
            )
        ).scalar_one()
        or 0
    )
    duplicates_count = int((await db.execute(select(func.count(OpportunityDuplicate.id)))).scalar_one() or 0)
    changes_count = int((await db.execute(select(func.count(OpportunityChange.id)))).scalar_one() or 0)
    unresolved_errors = int(
        (
            await db.execute(
                select(func.count(IngestionError.id)).where(IngestionError.resolved.is_(False))
            )
        ).scalar_one()
        or 0
    )
    return {
        "total_sources": len(sources),
        "active_sources": active_sources,
        "healthy_sources": healthy_sources,
        "failed_sources": failed_sources,
        "pending_verification": pending_verification,
        "expired_opportunities": expired_count,
        "duplicates_detected": duplicates_count,
        "changes_recorded": changes_count,
        "unresolved_errors": unresolved_errors,
    }


@router.get("/duplicates")
async def admin_list_duplicates(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    rows = (
        await db.execute(select(OpportunityDuplicate).order_by(OpportunityDuplicate.created_at.desc()).limit(30))
    ).scalars().all()
    return [
        {
            "id": str(d.id),
            "canonical_opportunity_id": str(d.canonical_opportunity_id),
            "duplicate_title": d.duplicate_title,
            "duplicate_url": d.duplicate_url,
            "similarity_score": d.similarity_score,
            "status": d.status,
            "created_at": d.created_at.isoformat(),
        }
        for d in rows
    ]


@router.get("/errors")
async def admin_list_ingestion_errors(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    rows = (
        await db.execute(select(IngestionError).order_by(IngestionError.created_at.desc()).limit(30))
    ).scalars().all()
    return [
        {
            "id": str(e.id),
            "source_id": str(e.source_id),
            "stage": e.stage,
            "error_message": e.error_message,
            "resolved": e.resolved,
            "created_at": e.created_at.isoformat(),
        }
        for e in rows
    ]


@router.post("/sources", status_code=status.HTTP_201_CREATED)
async def admin_create_source(
    payload: OpportunitySourceCreateRequest,
    admin_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    source = OpportunitySource(
        name=payload.name.strip(),
        source_type=payload.source_type.strip(),
        base_url=payload.base_url.strip(),
        feed_url=payload.feed_url.strip() if payload.feed_url else None,
        is_official=payload.is_official,
        robots_checked=payload.robots_checked,
    )
    db.add(source)
    await db.flush()
    await record_audit_log(
        db,
        action="admin.source_created",
        actor_user_id=admin_user.id,
        target_type="opportunity_source",
        target_id=str(source.id),
        details={"name": source.name, "base_url": source.base_url},
    )
    await db.commit()
    return {"id": str(source.id), "name": source.name}


@router.get("/audit-logs")
async def admin_recent_audit_logs(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    rows = (
        await db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(50))
    ).scalars().all()
    return [
        {
            "id": str(a.id),
            "action": a.action,
            "target_type": a.target_type,
            "target_id": a.target_id,
            "details": a.details,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]
