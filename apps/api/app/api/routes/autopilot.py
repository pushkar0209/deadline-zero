from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db_session
from app.models.integrations import (
    AutomationRule,
    AutomationRun,
    GoogleConnection,
    NotificationPreference,
)
from app.models.radar import Opportunity, OpportunityStatus, OpportunityVerificationStatus
from app.models.student import (
    AcademicProfile,
    CareerPreference,
    StudentDocument,
    StudentProfile,
    StudentSkill,
)
from app.models.student_platform import OpportunityEligibility, OpportunitySkill
from app.models.user import User
from app.services.notification_engine import dispatch_smart_notification
from app.services.student_matcher import evaluate_student_opportunity_match

router = APIRouter(prefix="/student/autopilot", tags=["opportunity-autopilot"])


class AutopilotRuleUpdate(BaseModel):
    is_enabled: bool = True
    categories: list[str] = Field(default_factory=lambda: ["internships", "hackathons", "scholarships"])
    preferred_work_modes: list[str] = Field(default_factory=list)
    target_roles: list[str] = Field(default_factory=list)
    min_match_score: int = Field(default=65, ge=0, le=100)
    auto_sync_calendar: bool = False
    notify_on_match: bool = True


async def _get_or_create_rule(db: AsyncSession, user_id) -> AutomationRule:
    rule = (
        await db.execute(select(AutomationRule).where(AutomationRule.user_id == user_id))
    ).scalar_one_or_none()
    if rule is None:
        rule = AutomationRule(user_id=user_id)
        db.add(rule)
        await db.flush()
    return rule


@router.get("/status")
async def get_autopilot_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    rule = await _get_or_create_rule(db, current_user.id)
    runs = (
        await db.execute(
            select(AutomationRun)
            .where(AutomationRun.user_id == current_user.id)
            .order_by(AutomationRun.ran_at.desc())
            .limit(10)
        )
    ).scalars().all()
    google_conn = (
        await db.execute(select(GoogleConnection).where(GoogleConnection.user_id == current_user.id))
    ).scalar_one_or_none()
    await db.commit()
    return {
        "rule": {
            "is_enabled": rule.is_enabled,
            "categories": rule.categories,
            "preferred_work_modes": rule.preferred_work_modes,
            "target_roles": rule.target_roles,
            "min_match_score": rule.min_match_score,
            "auto_sync_calendar": rule.auto_sync_calendar,
            "notify_on_match": rule.notify_on_match,
        },
        "google_calendar_connected": bool(google_conn and google_conn.is_active),
        "human_approval_policy": "Autopilot discovers, scores, prepares checklists, and notifies. It never submits applications or paid registrations without your explicit action.",
        "runs": [
            {
                "id": str(r.id),
                "status": r.status,
                "matched_count": r.matched_count,
                "high_match_count": r.high_match_count,
                "notifications_sent": r.notifications_sent,
                "calendar_synced": r.calendar_synced,
                "summary": r.summary,
                "ran_at": r.ran_at.isoformat(),
            }
            for r in runs
        ],
    }


@router.put("/rules")
async def update_autopilot_rules(
    payload: AutopilotRuleUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    rule = await _get_or_create_rule(db, current_user.id)
    for k, v in payload.model_dump().items():
        setattr(rule, k, v)
    await db.commit()
    return payload.model_dump()


@router.post("/run")
async def run_autopilot_now(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    rule = await _get_or_create_rule(db, current_user.id)
    if not rule.is_enabled:
        run = AutomationRun(
            user_id=current_user.id,
            status="paused",
            summary="Autopilot is paused by student.",
            ran_at=datetime.now(UTC),
        )
        db.add(run)
        await db.commit()
        return {"status": "paused", "summary": run.summary}

    profile = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))).scalar_one_or_none()
    academic = (await db.execute(select(AcademicProfile).where(AcademicProfile.user_id == current_user.id))).scalar_one_or_none()
    prefs = (await db.execute(select(CareerPreference).where(CareerPreference.user_id == current_user.id))).scalar_one_or_none()
    notif_pref = (await db.execute(select(NotificationPreference).where(NotificationPreference.user_id == current_user.id))).scalar_one_or_none()
    skills = list((await db.execute(select(StudentSkill).where(StudentSkill.user_id == current_user.id))).scalars().all())
    docs = list((await db.execute(select(StudentDocument).where(StudentDocument.user_id == current_user.id))).scalars().all())

    opps = list(
        (
            await db.execute(
                select(Opportunity).where(
                    Opportunity.verification_status.notin_(
                        [OpportunityVerificationStatus.EXPIRED.value, OpportunityVerificationStatus.REMOVED.value]
                    ),
                    Opportunity.tender_status != OpportunityStatus.CLOSED.value,
                )
            )
        )
        .scalars()
        .all()
    )

    matched_count = 0
    high_match_count = 0
    notifications_sent = 0

    for opp in opps:
        if rule.categories and opp.category not in rule.categories:
            continue
        opp_skills = list((await db.execute(select(OpportunitySkill).where(OpportunitySkill.opportunity_id == opp.id))).scalars().all())
        elig = (await db.execute(select(OpportunityEligibility).where(OpportunityEligibility.opportunity_id == opp.id))).scalar_one_or_none()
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
        matched_count += 1
        if res.match_score >= rule.min_match_score:
            high_match_count += 1
            if rule.notify_on_match:
                sent = await dispatch_smart_notification(
                    db,
                    user=current_user,
                    pref=notif_pref,
                    notification_type="autopilot_match",
                    dedup_key=f"autopilot:{current_user.id}:{opp.id}",
                    title=f"Autopilot Match ({round(res.match_score)}%): {opp.title}",
                    message=f"{opp.issuing_authority} · Status: {res.eligibility_status}. Review requirements before applying.",
                    opportunity_id=opp.id,
                    apply_url=opp.official_apply_url or opp.original_url,
                    organization=opp.issuing_authority,
                    deadline_str=opp.submission_deadline.strftime("%Y-%m-%d") if opp.submission_deadline else "Check portal",
                )
                if sent:
                    notifications_sent += 1

    run = AutomationRun(
        user_id=current_user.id,
        status="completed",
        matched_count=matched_count,
        high_match_count=high_match_count,
        notifications_sent=notifications_sent,
        calendar_synced=0,
        summary=f"Evaluated {matched_count} opportunities; found {high_match_count} high-match opportunities (>= {rule.min_match_score}%).",
        ran_at=datetime.now(UTC),
    )
    db.add(run)
    await db.commit()
    return {
        "status": run.status,
        "matched_count": run.matched_count,
        "high_match_count": run.high_match_count,
        "notifications_sent": run.notifications_sent,
        "summary": run.summary,
    }
