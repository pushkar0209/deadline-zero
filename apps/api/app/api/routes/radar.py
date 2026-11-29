import uuid
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_org_membership, require_org_roles
from app.db.session import get_db_session
from app.models.bids import Notification, NotificationType
from app.models.organization import OrganizationMember, OrganizationRole
from app.models.radar import Corrigendum, Opportunity, OpportunityStatus, ProcurementSource
from app.schemas.radar import (
    CorrigendumCreate,
    CorrigendumResponse,
    OpportunityCreate,
    OpportunityResponse,
    ProcurementSourceCreate,
    ProcurementSourceResponse,
)
from app.services.audit import record_audit_log

router = APIRouter(prefix="/organizations/{org_id}", tags=["opportunity-radar"])

WRITE_ROLES = (
    OrganizationRole.OWNER,
    OrganizationRole.ADMIN,
    OrganizationRole.BD_MANAGER,
    OrganizationRole.TENDER_MANAGER,
)


@router.post(
    "/sources", response_model=ProcurementSourceResponse, status_code=status.HTTP_201_CREATED
)
async def create_procurement_source(
    payload: ProcurementSourceCreate,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    source = ProcurementSource(
        organization_id=membership.organization_id,
        name=payload.name.strip(),
        portal_url=payload.portal_url.strip(),
        jurisdiction=payload.jurisdiction.strip() if payload.jurisdiction else None,
        is_official=payload.is_official,
        last_checked_at=datetime.now(UTC),
    )
    db.add(source)
    await db.flush()
    await record_audit_log(
        db,
        action="radar.source_created",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="procurement_source",
        target_id=str(source.id),
        details={"name": source.name, "is_official": source.is_official},
    )
    await db.commit()
    await db.refresh(source)
    return ProcurementSourceResponse.model_validate(source)


@router.get("/sources", response_model=list[ProcurementSourceResponse])
async def list_procurement_sources(
    membership: OrganizationMember = Depends(get_current_org_membership),
    db: AsyncSession = Depends(get_db_session),
):
    sources = (
        (
            await db.execute(
                select(ProcurementSource)
                .where(ProcurementSource.organization_id == membership.organization_id)
                .order_by(ProcurementSource.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [ProcurementSourceResponse.model_validate(s) for s in sources]


@router.post(
    "/opportunities", response_model=OpportunityResponse, status_code=status.HTTP_201_CREATED
)
async def ingest_verified_opportunity(
    payload: OpportunityCreate,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    source = (
        await db.execute(
            select(ProcurementSource).where(
                ProcurementSource.id == payload.source_id,
                ProcurementSource.organization_id == membership.organization_id,
                ProcurementSource.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if source is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Verified procurement source not found"
        )
    if not source.is_official:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only verified official procurement sources may publish live opportunities",
        )

    ext_ref = payload.external_reference.strip()
    dup = (
        await db.execute(
            select(Opportunity).where(
                Opportunity.organization_id == membership.organization_id,
                Opportunity.external_reference == ext_ref,
            )
        )
    ).scalar_one_or_none()
    if dup is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Duplicate opportunity reference '{ext_ref}'",
        )

    now = datetime.now(UTC)
    source.last_checked_at = now
    opp = Opportunity(
        organization_id=membership.organization_id,
        source_id=source.id,
        external_reference=ext_ref,
        title=payload.title.strip(),
        category=payload.category.strip(),
        issuing_authority=payload.issuing_authority.strip(),
        state=payload.state.strip() if payload.state else None,
        location=payload.location.strip() if payload.location else None,
        original_url=payload.original_url.strip(),
        published_at=payload.published_at,
        submission_deadline=payload.submission_deadline,
        last_checked_at=now,
        estimated_value_inr=payload.estimated_value_inr,
        tender_status=OpportunityStatus.LIVE.value,
        is_verified_source=True,
        summary=payload.summary.strip() if payload.summary else None,
        tender_document_id=payload.tender_document_id,
    )
    db.add(opp)
    await db.flush()

    db.add(
        Notification(
            organization_id=membership.organization_id,
            notification_type=NotificationType.NEW_OPPORTUNITY.value,
            title=f"New opportunity: {opp.title}",
            message=f"{opp.issuing_authority} ({opp.external_reference})",
            entity_type="opportunity",
            entity_id=str(opp.id),
        )
    )

    await record_audit_log(
        db,
        action="radar.opportunity_ingested",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="opportunity",
        target_id=str(opp.id),
        details={"external_reference": ext_ref, "source_id": str(source.id)},
    )
    await db.commit()
    await db.refresh(opp)

    return OpportunityResponse(
        id=opp.id,
        organization_id=opp.organization_id,
        source_id=opp.source_id,
        external_reference=opp.external_reference,
        title=opp.title,
        category=opp.category,
        issuing_authority=opp.issuing_authority,
        state=opp.state,
        location=opp.location,
        original_url=opp.original_url,
        published_at=opp.published_at,
        submission_deadline=opp.submission_deadline,
        last_checked_at=opp.last_checked_at,
        estimated_value_inr=opp.estimated_value_inr,
        tender_status=opp.tender_status,
        is_verified_source=opp.is_verified_source,
        summary=opp.summary,
        tender_document_id=opp.tender_document_id,
        corrigenda=[],
        created_at=opp.created_at,
    )


@router.get("/opportunities", response_model=list[OpportunityResponse])
async def list_opportunities(
    category: str | None = Query(default=None),
    state: str | None = Query(default=None),
    tender_status: str | None = Query(default=None),
    issuing_authority: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    min_value: Decimal | None = Query(default=None, ge=0),
    max_value: Decimal | None = Query(default=None, ge=0),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    membership: OrganizationMember = Depends(get_current_org_membership),
    db: AsyncSession = Depends(get_db_session),
):
    stmt = select(Opportunity).where(
        Opportunity.organization_id == membership.organization_id,
        Opportunity.is_verified_source.is_(True),
    )
    if category:
        stmt = stmt.where(Opportunity.category.ilike(f"%{category.strip()}%"))
    if state:
        stmt = stmt.where(Opportunity.state.ilike(f"%{state.strip()}%"))
    if tender_status:
        stmt = stmt.where(Opportunity.tender_status == tender_status.strip())
    if issuing_authority:
        stmt = stmt.where(Opportunity.issuing_authority.ilike(f"%{issuing_authority.strip()}%"))
    if keyword:
        pattern = f"%{keyword.strip()}%"
        stmt = stmt.where(
            or_(
                Opportunity.title.ilike(pattern),
                Opportunity.external_reference.ilike(pattern),
                Opportunity.summary.ilike(pattern),
            )
        )
    if min_value is not None:
        stmt = stmt.where(Opportunity.estimated_value_inr >= min_value)
    if max_value is not None:
        stmt = stmt.where(Opportunity.estimated_value_inr <= max_value)

    stmt = stmt.order_by(Opportunity.created_at.desc()).limit(limit).offset(offset)
    opps = list((await db.execute(stmt)).scalars().all())

    results: list[OpportunityResponse] = []
    for opp in opps:
        corrs = list(
            (
                await db.execute(
                    select(Corrigendum)
                    .where(Corrigendum.opportunity_id == opp.id)
                    .order_by(Corrigendum.issued_at.desc())
                )
            )
            .scalars()
            .all()
        )
        results.append(
            OpportunityResponse(
                id=opp.id,
                organization_id=opp.organization_id,
                source_id=opp.source_id,
                external_reference=opp.external_reference,
                title=opp.title,
                category=opp.category,
                issuing_authority=opp.issuing_authority,
                state=opp.state,
                location=opp.location,
                original_url=opp.original_url,
                published_at=opp.published_at,
                submission_deadline=opp.submission_deadline,
                last_checked_at=opp.last_checked_at,
                estimated_value_inr=opp.estimated_value_inr,
                tender_status=opp.tender_status,
                is_verified_source=opp.is_verified_source,
                summary=opp.summary,
                tender_document_id=opp.tender_document_id,
                corrigenda=[CorrigendumResponse.model_validate(c) for c in corrs],
                created_at=opp.created_at,
            )
        )
    return results


@router.post(
    "/opportunities/{opportunity_id}/corrigenda",
    response_model=CorrigendumResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_corrigendum(
    opportunity_id: uuid.UUID,
    payload: CorrigendumCreate,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    opp = (
        await db.execute(
            select(Opportunity).where(
                Opportunity.id == opportunity_id,
                Opportunity.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if opp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Opportunity not found")

    now = datetime.now(UTC)
    corr = Corrigendum(
        organization_id=membership.organization_id,
        opportunity_id=opp.id,
        title=payload.title.strip(),
        summary=payload.summary.strip(),
        source_url=payload.source_url.strip() if payload.source_url else None,
        new_submission_deadline=payload.new_submission_deadline,
        issued_at=now,
    )
    db.add(corr)
    opp.tender_status = OpportunityStatus.CORRIGENDUM_ISSUED.value
    opp.last_checked_at = now
    if payload.new_submission_deadline is not None:
        opp.submission_deadline = payload.new_submission_deadline

    await db.flush()
    db.add(
        Notification(
            organization_id=membership.organization_id,
            notification_type=NotificationType.TENDER_CORRIGENDUM.value,
            title=f"Corrigendum issued: {opp.title}",
            message=corr.summary,
            entity_type="opportunity",
            entity_id=str(opp.id),
        )
    )
    await record_audit_log(
        db,
        action="radar.corrigendum_recorded",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="corrigendum",
        target_id=str(corr.id),
        details={"opportunity_id": str(opp.id)},
    )
    await db.commit()
    await db.refresh(corr)
    return CorrigendumResponse.model_validate(corr)
