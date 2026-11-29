from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_org_membership
from app.db.session import get_db_session
from app.models.bids import BidProject, BidStatus, BidTask, BidTaskStatus, Notification
from app.models.company_dna import (
    CompanyCertification,
    CompanyFinancial,
    CompanyProfile,
    CompanyProject,
    CompanyService,
)
from app.models.intelligence import CompanyTenderMatch, EligibilityAssessment, EligibilityStatus
from app.models.organization import OrganizationMember
from app.models.radar import Opportunity, OpportunityStatus
from app.models.tender import TenderDocument
from app.models.vault import Credential
from app.schemas.bids import DashboardMetricsResponse
from app.services.company_dna import compute_company_dna_summary

router = APIRouter(prefix="/organizations/{org_id}/dashboard", tags=["dashboard"])

CLOSED_BID_STATUSES = (
    BidStatus.SUBMITTED.value,
    BidStatus.WON.value,
    BidStatus.LOST.value,
    BidStatus.WITHDRAWN.value,
    BidStatus.NOT_QUALIFIED.value,
)


@router.get("", response_model=DashboardMetricsResponse)
async def get_dashboard_metrics(
    membership: OrganizationMember = Depends(get_current_org_membership),
    db: AsyncSession = Depends(get_db_session),
):
    org_id = membership.organization_id
    now = datetime.now(UTC)
    seven_days_ago = now - timedelta(days=7)
    seven_days_ahead = now + timedelta(days=7)
    thirty_days_ahead_date = date.today() + timedelta(days=30)

    total_opportunities = (
        await db.execute(
            select(func.count(Opportunity.id)).where(
                Opportunity.organization_id == org_id,
                Opportunity.is_verified_source.is_(True),
            )
        )
    ).scalar_one()

    new_opportunities = (
        await db.execute(
            select(func.count(Opportunity.id)).where(
                Opportunity.organization_id == org_id,
                Opportunity.is_verified_source.is_(True),
                Opportunity.created_at >= seven_days_ago,
            )
        )
    ).scalar_one()

    relevant_opportunities = (
        await db.execute(
            select(func.count(CompanyTenderMatch.id)).where(
                CompanyTenderMatch.organization_id == org_id,
                CompanyTenderMatch.overall_score >= 60.0,
            )
        )
    ).scalar_one()

    opportunities_requiring_review = (
        await db.execute(
            select(func.count(func.distinct(EligibilityAssessment.tender_document_id))).where(
                EligibilityAssessment.organization_id == org_id,
                EligibilityAssessment.human_status.is_(None),
                EligibilityAssessment.status.in_(
                    [EligibilityStatus.REVIEW.value, EligibilityStatus.UNKNOWN.value]
                ),
            )
        )
    ).scalar_one()

    upcoming_deadlines = (
        await db.execute(
            select(func.count(Opportunity.id)).where(
                Opportunity.organization_id == org_id,
                Opportunity.tender_status.in_(
                    [OpportunityStatus.LIVE.value, OpportunityStatus.CORRIGENDUM_ISSUED.value]
                ),
                Opportunity.submission_deadline.is_not(None),
                Opportunity.submission_deadline >= now,
                Opportunity.submission_deadline <= seven_days_ahead,
            )
        )
    ).scalar_one()

    active_bids = (
        await db.execute(
            select(func.count(BidProject.id)).where(
                BidProject.organization_id == org_id,
                BidProject.status.not_in(CLOSED_BID_STATUSES),
            )
        )
    ).scalar_one()

    pending_documentation = (
        await db.execute(
            select(func.count(BidTask.id)).where(
                BidTask.organization_id == org_id,
                BidTask.status != BidTaskStatus.DONE.value,
            )
        )
    ).scalar_one()

    expiring_credentials = (
        await db.execute(
            select(func.count(Credential.id)).where(
                Credential.organization_id == org_id,
                Credential.expiry_date.is_not(None),
                Credential.expiry_date <= thirty_days_ahead_date,
            )
        )
    ).scalar_one()

    unread_notifications = (
        await db.execute(
            select(func.count(Notification.id)).where(
                Notification.organization_id == org_id,
                Notification.is_read.is_(False),
            )
        )
    ).scalar_one()

    profile = (
        await db.execute(select(CompanyProfile).where(CompanyProfile.organization_id == org_id))
    ).scalar_one_or_none()
    services = list(
        (await db.execute(select(CompanyService).where(CompanyService.organization_id == org_id)))
        .scalars()
        .all()
    )
    financials = list(
        (
            await db.execute(
                select(CompanyFinancial).where(CompanyFinancial.organization_id == org_id)
            )
        )
        .scalars()
        .all()
    )
    projects = list(
        (await db.execute(select(CompanyProject).where(CompanyProject.organization_id == org_id)))
        .scalars()
        .all()
    )
    certifications = list(
        (
            await db.execute(
                select(CompanyCertification).where(CompanyCertification.organization_id == org_id)
            )
        )
        .scalars()
        .all()
    )
    dna_summary = compute_company_dna_summary(
        profile=profile,
        services=services,
        financials=financials,
        projects=projects,
        certifications=certifications,
    )

    recent_opps = (
        (
            await db.execute(
                select(Opportunity)
                .where(
                    Opportunity.organization_id == org_id,
                    Opportunity.is_verified_source.is_(True),
                )
                .order_by(Opportunity.created_at.desc())
                .limit(5)
            )
        )
        .scalars()
        .all()
    )
    recent_tenders = (
        (
            await db.execute(
                select(TenderDocument)
                .where(TenderDocument.organization_id == org_id)
                .order_by(TenderDocument.created_at.desc())
                .limit(5)
            )
        )
        .scalars()
        .all()
    )
    recent_bids = (
        (
            await db.execute(
                select(BidProject)
                .where(BidProject.organization_id == org_id)
                .order_by(BidProject.updated_at.desc())
                .limit(5)
            )
        )
        .scalars()
        .all()
    )

    return DashboardMetricsResponse(
        total_opportunities=total_opportunities,
        new_opportunities=new_opportunities,
        relevant_opportunities=relevant_opportunities,
        opportunities_requiring_review=opportunities_requiring_review,
        upcoming_deadlines=upcoming_deadlines,
        active_bids=active_bids,
        pending_documentation=pending_documentation,
        expiring_credentials=expiring_credentials,
        unread_notifications=unread_notifications,
        company_dna_completeness=dna_summary.completeness_percent,
        recent_opportunities=[
            {
                "id": str(o.id),
                "external_reference": o.external_reference,
                "title": o.title,
                "issuing_authority": o.issuing_authority,
                "category": o.category,
                "submission_deadline": (
                    o.submission_deadline.isoformat() if o.submission_deadline else None
                ),
                "tender_status": o.tender_status,
            }
            for o in recent_opps
        ],
        recent_tenders=[
            {
                "id": str(t.id),
                "title": t.title or t.original_filename,
                "extraction_status": t.extraction_status,
                "page_count": t.page_count,
                "created_at": t.created_at.isoformat(),
            }
            for t in recent_tenders
        ],
        active_bid_pipeline=[
            {
                "id": str(b.id),
                "title": b.title,
                "decision": b.decision,
                "status": b.status,
                "submission_deadline": (
                    b.submission_deadline.isoformat() if b.submission_deadline else None
                ),
            }
            for b in recent_bids
        ],
    )
