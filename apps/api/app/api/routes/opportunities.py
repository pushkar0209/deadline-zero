import asyncio
import json
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import AsyncSessionLocal, get_db_session
from app.models.pipeline_v2 import OpportunityChange, OpportunitySourceReference
from app.models.radar import Opportunity, OpportunityStatus, OpportunityVerificationStatus
from app.models.student import (
    AcademicProfile,
    CareerPreference,
    StudentDocument,
    StudentProfile,
    StudentSkill,
)
from app.models.student_platform import (
    OpportunityCategory,
    OpportunityEligibility,
    OpportunityMatch,
    OpportunitySkill,
    SavedOpportunity,
)
from app.models.user import User
from app.schemas.opportunities import (
    OpportunityCategoryResponse,
    OpportunityEligibilitySchema,
    OpportunityItemResponse,
    OpportunitySkillSchema,
)
from app.services.student_matcher import evaluate_student_opportunity_match

router = APIRouter(prefix="/opportunities", tags=["opportunities"])

STUDENT_CATEGORIES: list[tuple[str, str, str]] = [
    ("internships", "Internships", "Paid and unpaid industry internships for students"),
    ("full-time-jobs", "Full-time jobs", "Entry-level and graduate full-time roles"),
    ("part-time-jobs", "Part-time jobs", "Flexible part-time student roles"),
    ("hackathons", "Hackathons", "National and campus coding hackathons"),
    ("coding-competitions", "Coding competitions", "Competitive programming and algorithmic contests"),
    ("scholarships", "Scholarships", "Merit, need-based, and STEM student scholarships"),
    ("research-internships", "Research internships", "Academic and R&D lab internships"),
    ("fellowships", "Fellowships", "Student fellowships and leadership cohorts"),
    ("workshops", "Workshops", "Hands-on technical and career workshops"),
    ("conferences", "Conferences", "Student-accessible tech and research conferences"),
    ("technical-events", "Technical events", "Campus and developer community events"),
    ("online-courses", "Online courses", "Structured MOOCs and guided cohorts"),
    ("certifications", "Certifications", "Industry-recognized credential programs"),
    ("placement-drives", "Placement drives", "Campus and off-campus hiring drives"),
    ("startup-programs", "Startup programs", "Incubators, accelerators, and founder grants"),
    ("innovation-challenges", "Innovation challenges", "Corporate and government innovation challenges"),
    ("government-opportunities", "Government opportunities", "Public sector, PSU, and ministry programs"),
]


async def ensure_categories_seeded(db: AsyncSession) -> list[OpportunityCategory]:
    existing = list(
        (await db.execute(select(OpportunityCategory).order_by(OpportunityCategory.name.asc())))
        .scalars()
        .all()
    )
    existing_slugs = {c.slug for c in existing}
    added = False
    for slug, name, desc in STUDENT_CATEGORIES:
        if slug not in existing_slugs:
            cat = OpportunityCategory(slug=slug, name=name, description=desc)
            db.add(cat)
            existing.append(cat)
            added = True
    if added:
        await db.commit()
    return sorted(existing, key=lambda c: c.name)


async def _serialize_opportunities(
    db: AsyncSession,
    opps: list[Opportunity],
    user_id: uuid.UUID | None = None,
) -> list[OpportunityItemResponse]:
    if not opps:
        return []
    opp_ids = [o.id for o in opps]
    skills_rows = (
        await db.execute(select(OpportunitySkill).where(OpportunitySkill.opportunity_id.in_(opp_ids)))
    ).scalars().all()
    elig_rows = (
        await db.execute(
            select(OpportunityEligibility).where(OpportunityEligibility.opportunity_id.in_(opp_ids))
        )
    ).scalars().all()
    saved_ids: set[uuid.UUID] = set()
    if user_id is not None:
        saved_ids = set(
            (
                await db.execute(
                    select(SavedOpportunity.opportunity_id).where(
                        SavedOpportunity.user_id == user_id,
                        SavedOpportunity.opportunity_id.in_(opp_ids),
                    )
                )
            )
            .scalars()
            .all()
        )

    skills_by_opp: dict[uuid.UUID, list[OpportunitySkillSchema]] = {}
    for s in skills_rows:
        skills_by_opp.setdefault(s.opportunity_id, []).append(
            OpportunitySkillSchema(skill_name=s.skill_name, is_mandatory=s.is_mandatory)
        )
    elig_by_opp: dict[uuid.UUID, OpportunityEligibilitySchema] = {
        e.opportunity_id: OpportunityEligibilitySchema(
            eligible_degrees=e.eligible_degrees,
            eligible_branches=e.eligible_branches,
            eligible_years=e.eligible_years,
            eligible_graduation_years=e.eligible_graduation_years,
            eligible_universities=e.eligible_universities,
            eligible_colleges=e.eligible_colleges,
            min_cgpa=e.min_cgpa,
            max_active_backlogs=e.max_active_backlogs,
            experience_required=e.experience_required,
            eligibility_notes=e.eligibility_notes,
        )
        for e in elig_rows
    }

    return [
        OpportunityItemResponse(
            id=o.id,
            external_reference=o.external_reference,
            title=o.title,
            category=o.category,
            issuing_authority=o.issuing_authority,
            location=o.location,
            state=o.state,
            work_mode=o.work_mode,
            original_url=o.original_url,
            official_apply_url=o.official_apply_url,
            application_open_at=o.application_open_at,
            published_at=o.published_at,
            submission_deadline=o.submission_deadline,
            last_checked_at=o.last_checked_at,
            stipend_min_inr=o.stipend_min_inr,
            stipend_max_inr=o.stipend_max_inr,
            prize_amount_inr=o.prize_amount_inr,
            registration_fee_inr=o.registration_fee_inr,
            tender_status=o.tender_status,
            verification_status=o.verification_status,
            is_open_to_all=o.is_open_to_all,
            popularity_count=o.popularity_count,
            summary=o.summary,
            metadata_json=o.metadata_json,
            skills=skills_by_opp.get(o.id, []),
            eligibility=elig_by_opp.get(o.id),
            is_saved=o.id in saved_ids,
            created_at=o.created_at,
        )
        for o in opps
    ]


@router.get("/categories", response_model=list[OpportunityCategoryResponse])
async def list_categories(db: AsyncSession = Depends(get_db_session)):
    cats = await ensure_categories_seeded(db)
    return [OpportunityCategoryResponse.model_validate(c) for c in cats]


@router.get("/live-stats")
async def get_live_opportunity_stats(
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    rows = (
        await db.execute(
            select(Opportunity.category, func.count(Opportunity.id), func.max(Opportunity.last_checked_at))
            .where(
                Opportunity.verification_status.notin_(
                    [OpportunityVerificationStatus.EXPIRED.value, OpportunityVerificationStatus.REMOVED.value]
                ),
                Opportunity.tender_status != OpportunityStatus.CLOSED.value,
            )
            .group_by(Opportunity.category)
        )
    ).all()
    by_category = {cat: int(cnt) for cat, cnt, _ in rows}
    latest = max((ts for _, _, ts in rows if ts is not None), default=None)
    return {
        "total_live": sum(by_category.values()),
        "by_category": by_category,
        "last_checked_at": latest.isoformat() if latest else None,
    }


@router.get("/stream")
async def stream_live_opportunities() -> StreamingResponse:
    """Server-Sent Events endpoint emitting live opportunity count & freshness updates."""

    async def event_generator():
        last_signature = None
        for _ in range(12):
            async with AsyncSessionLocal() as db:
                stats = await get_live_opportunity_stats(db)
            sig = f"{stats['total_live']}:{stats['last_checked_at']}"
            if sig != last_signature:
                last_signature = sig
                yield f"event: stats\ndata: {json.dumps(stats)}\n\n"
            else:
                yield "event: ping\ndata: {}\n\n"
            await asyncio.sleep(15)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/{opportunity_id}/changes")
async def get_opportunity_change_history(
    opportunity_id: uuid.UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    changes = (
        await db.execute(
            select(OpportunityChange)
            .where(OpportunityChange.opportunity_id == opportunity_id)
            .order_by(OpportunityChange.detected_at.desc())
            .limit(20)
        )
    ).scalars().all()
    refs = (
        await db.execute(
            select(OpportunitySourceReference).where(
                OpportunitySourceReference.opportunity_id == opportunity_id
            )
        )
    ).scalars().all()
    return {
        "changes": [
            {
                "id": str(c.id),
                "changed_fields": c.changed_fields,
                "previous_values": c.previous_values,
                "new_values": c.new_values,
                "change_summary": c.change_summary,
                "detected_at": c.detected_at.isoformat(),
            }
            for c in changes
        ],
        "source_references": [
            {
                "source_id": str(r.source_id),
                "external_id": r.external_id,
                "source_url": r.source_url,
                "last_seen_at": r.last_seen_at.isoformat(),
            }
            for r in refs
        ],
    }


@router.get("", response_model=list[OpportunityItemResponse])
async def discover_opportunities(
    q: str | None = Query(default=None),
    category: str | None = Query(default=None),
    branch: str | None = Query(default=None),
    year: int | None = Query(default=None, ge=1, le=6),
    location: str | None = Query(default=None),
    work_mode: str | None = Query(default=None),
    paid_only: bool = Query(default=False),
    min_stipend: float | None = Query(default=None, ge=0),
    deadline_within_days: int | None = Query(default=None, ge=1, le=365),
    organization: str | None = Query(default=None),
    skill: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
    include_expired: bool = Query(default=False),
    sort_by: str = Query(default="recent"),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[OpportunityItemResponse]:
    stmt = select(Opportunity).where(
        Opportunity.verification_status != OpportunityVerificationStatus.REMOVED.value
    )
    if not include_expired:
        stmt = stmt.where(
            Opportunity.verification_status != OpportunityVerificationStatus.EXPIRED.value,
            Opportunity.tender_status != OpportunityStatus.CLOSED.value,
        )
    if category:
        stmt = stmt.where(func.lower(Opportunity.category) == category.strip().lower())
    if location:
        loc_pat = f"%{location.strip()}%"
        stmt = stmt.where(
            or_(Opportunity.location.ilike(loc_pat), Opportunity.state.ilike(loc_pat))
        )
    if work_mode:
        stmt = stmt.where(func.lower(Opportunity.work_mode) == work_mode.strip().lower())
    if organization:
        stmt = stmt.where(Opportunity.issuing_authority.ilike(f"%{organization.strip()}%"))
    if verification_status:
        stmt = stmt.where(
            Opportunity.verification_status == verification_status.strip().lower()
        )
    if paid_only:
        stmt = stmt.where(
            or_(Opportunity.stipend_min_inr > 0, Opportunity.prize_amount_inr > 0)
        )
    if min_stipend is not None:
        stmt = stmt.where(
            or_(
                Opportunity.stipend_min_inr >= min_stipend,
                Opportunity.stipend_max_inr >= min_stipend,
            )
        )
    if deadline_within_days is not None:
        now = datetime.now(UTC)
        stmt = stmt.where(
            Opportunity.submission_deadline.is_not(None),
            Opportunity.submission_deadline >= now,
            Opportunity.submission_deadline <= now + timedelta(days=deadline_within_days),
        )
    if q:
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Opportunity.title.ilike(pat),
                Opportunity.issuing_authority.ilike(pat),
                Opportunity.summary.ilike(pat),
            )
        )

    if sort_by == "deadline":
        stmt = stmt.order_by(Opportunity.submission_deadline.asc().nulls_last())
    elif sort_by == "stipend":
        stmt = stmt.order_by(Opportunity.stipend_max_inr.desc().nulls_last())
    elif sort_by == "popular":
        stmt = stmt.order_by(Opportunity.popularity_count.desc(), Opportunity.created_at.desc())
    else:
        stmt = stmt.order_by(Opportunity.created_at.desc())

    rows = list((await db.execute(stmt.limit(200))).scalars().all())
    serialized = await _serialize_opportunities(db, rows, user_id=current_user.id)

    # Apply skill, branch, and academic year filters cleanly across JSON/relational criteria
    filtered: list[OpportunityItemResponse] = []
    for item in serialized:
        if skill:
            sk_lower = skill.strip().lower()
            if not any(sk_lower in s.skill_name.lower() for s in item.skills):
                continue
        if branch and not item.is_open_to_all and item.eligibility and item.eligibility.eligible_branches:
            br_lower = branch.strip().lower()
            if not any(br_lower in b.lower() for b in item.eligibility.eligible_branches):
                continue
        if (
            year is not None
            and not item.is_open_to_all
            and item.eligibility
            and item.eligibility.eligible_years
            and year not in item.eligibility.eligible_years
        ):
            continue
        filtered.append(item)

    return filtered[offset : offset + limit]


@router.get("/recommended")
async def get_recommended_opportunities(
    limit: int = Query(default=20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[dict]:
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
    docs = list(
        (await db.execute(select(StudentDocument).where(StudentDocument.user_id == current_user.id)))
        .scalars()
        .all()
    )

    opps = list(
        (
            await db.execute(
                select(Opportunity)
                .where(
                    Opportunity.verification_status.notin_(
                        [
                            OpportunityVerificationStatus.REMOVED.value,
                            OpportunityVerificationStatus.EXPIRED.value,
                        ]
                    ),
                    Opportunity.tender_status != OpportunityStatus.CLOSED.value,
                )
                .order_by(Opportunity.created_at.desc())
                .limit(100)
            )
        )
        .scalars()
        .all()
    )
    serialized = await _serialize_opportunities(db, opps, user_id=current_user.id)
    opp_ids = [o.id for o in opps]
    all_skills = list(
        (
            await db.execute(
                select(OpportunitySkill).where(OpportunitySkill.opportunity_id.in_(opp_ids))
            )
        )
        .scalars()
        .all()
    ) if opp_ids else []
    all_elig = list(
        (
            await db.execute(
                select(OpportunityEligibility).where(
                    OpportunityEligibility.opportunity_id.in_(opp_ids)
                )
            )
        )
        .scalars()
        .all()
    ) if opp_ids else []
    skills_map: dict[uuid.UUID, list[OpportunitySkill]] = {}
    for sk in all_skills:
        skills_map.setdefault(sk.opportunity_id, []).append(sk)
    elig_map = {e.opportunity_id: e for e in all_elig}

    results: list[dict] = []
    for opp, item in zip(opps, serialized, strict=True):
        match = evaluate_student_opportunity_match(
            profile=profile,
            academic=academic,
            skills=skills,
            preferences=prefs,
            documents=docs,
            opportunity=opp,
            opp_skills=skills_map.get(opp.id, []),
            eligibility=elig_map.get(opp.id),
        )
        results.append(
            {
                "opportunity": item.model_dump(mode="json"),
                "match_score": match.match_score,
                "eligibility_status": match.eligibility_status,
                "satisfied_requirements": match.satisfied_requirements,
                "missing_skills": match.missing_skills,
                "missing_documents": match.missing_documents,
                "eligibility_concerns": match.eligibility_concerns,
                "recommended_steps": match.recommended_steps,
            }
        )
    results.sort(key=lambda r: r["match_score"], reverse=True)
    return results[:limit]


@router.get("/{opportunity_id}", response_model=OpportunityItemResponse)
async def get_opportunity_detail(
    opportunity_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> OpportunityItemResponse:
    opp = (
        await db.execute(
            select(Opportunity).where(
                Opportunity.id == opportunity_id,
                Opportunity.verification_status != OpportunityVerificationStatus.REMOVED.value,
            )
        )
    ).scalar_one_or_none()
    if opp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Opportunity not found")
    opp.popularity_count += 1
    await db.commit()
    await db.refresh(opp)
    items = await _serialize_opportunities(db, [opp], user_id=current_user.id)
    return items[0]


@router.post("/{opportunity_id}/match")
async def evaluate_opportunity_match(
    opportunity_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    opp = (
        await db.execute(select(Opportunity).where(Opportunity.id == opportunity_id))
    ).scalar_one_or_none()
    if opp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Opportunity not found")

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
    docs = list(
        (await db.execute(select(StudentDocument).where(StudentDocument.user_id == current_user.id)))
        .scalars()
        .all()
    )
    opp_skills = list(
        (
            await db.execute(
                select(OpportunitySkill).where(OpportunitySkill.opportunity_id == opp.id)
            )
        )
        .scalars()
        .all()
    )
    elig = (
        await db.execute(
            select(OpportunityEligibility).where(OpportunityEligibility.opportunity_id == opp.id)
        )
    ).scalar_one_or_none()

    res = evaluate_student_opportunity_match(
        profile=profile,
        academic=academic,
        skills=skills,
        preferences=prefs,
        documents=docs,
        opportunity=opp,
        opp_skills=opp_skills,
        eligibility=elig,
    )

    existing_match = (
        await db.execute(
            select(OpportunityMatch).where(
                OpportunityMatch.user_id == current_user.id,
                OpportunityMatch.opportunity_id == opp.id,
            )
        )
    ).scalar_one_or_none()
    if existing_match is None:
        existing_match = OpportunityMatch(
            user_id=current_user.id,
            opportunity_id=opp.id,
            match_score=res.match_score,
            eligibility_status=res.eligibility_status,
            satisfied_requirements=res.satisfied_requirements,
            missing_skills=res.missing_skills,
            missing_documents=res.missing_documents,
            eligibility_concerns=res.eligibility_concerns,
            recommended_steps=res.recommended_steps,
        )
        db.add(existing_match)
    else:
        existing_match.match_score = res.match_score
        existing_match.eligibility_status = res.eligibility_status
        existing_match.satisfied_requirements = res.satisfied_requirements
        existing_match.missing_skills = res.missing_skills
        existing_match.missing_documents = res.missing_documents
        existing_match.eligibility_concerns = res.eligibility_concerns
        existing_match.recommended_steps = res.recommended_steps
    await db.commit()

    return {
        "opportunity_id": str(opp.id),
        "match_score": res.match_score,
        "eligibility_status": res.eligibility_status,
        "satisfied_requirements": res.satisfied_requirements,
        "missing_skills": res.missing_skills,
        "missing_documents": res.missing_documents,
        "eligibility_concerns": res.eligibility_concerns,
        "recommended_steps": res.recommended_steps,
        "advisory_note": "Match score and eligibility status are advisory only; always confirm final criteria on the official source portal.",
    }


@router.post("/{opportunity_id}/save", status_code=status.HTTP_201_CREATED)
async def save_opportunity(
    opportunity_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    opp = (
        await db.execute(select(Opportunity).where(Opportunity.id == opportunity_id))
    ).scalar_one_or_none()
    if opp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Opportunity not found")
    existing = (
        await db.execute(
            select(SavedOpportunity).where(
                SavedOpportunity.user_id == current_user.id,
                SavedOpportunity.opportunity_id == opportunity_id,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(SavedOpportunity(user_id=current_user.id, opportunity_id=opportunity_id))
        await db.commit()
    return {"saved": True, "opportunity_id": str(opportunity_id)}


@router.delete("/{opportunity_id}/save", status_code=status.HTTP_204_NO_CONTENT)
async def unsave_opportunity(
    opportunity_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    existing = (
        await db.execute(
            select(SavedOpportunity).where(
                SavedOpportunity.user_id == current_user.id,
                SavedOpportunity.opportunity_id == opportunity_id,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        await db.delete(existing)
        await db.commit()
