import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_org_membership, require_org_roles
from app.db.session import get_db_session
from app.models.bids import BidProject, BidTask, Notification, NotificationType
from app.models.organization import OrganizationMember, OrganizationRole
from app.models.radar import Opportunity
from app.models.tender import TenderDocument
from app.models.vault import Credential
from app.schemas.bids import (
    BidProjectCreate,
    BidProjectResponse,
    BidProjectUpdate,
    BidTaskCreate,
    BidTaskResponse,
    BidTaskUpdate,
    NotificationResponse,
)
from app.services.audit import record_audit_log

router = APIRouter(prefix="/organizations/{org_id}", tags=["bid-workspace"])

WRITE_ROLES = (
    OrganizationRole.OWNER,
    OrganizationRole.ADMIN,
    OrganizationRole.BD_MANAGER,
    OrganizationRole.TENDER_MANAGER,
)


async def _load_bid_response(db: AsyncSession, bid: BidProject) -> BidProjectResponse:
    tasks = list(
        (
            await db.execute(
                select(BidTask)
                .where(BidTask.bid_project_id == bid.id)
                .order_by(BidTask.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    return BidProjectResponse(
        id=bid.id,
        organization_id=bid.organization_id,
        opportunity_id=bid.opportunity_id,
        tender_document_id=bid.tender_document_id,
        owner_user_id=bid.owner_user_id,
        title=bid.title,
        decision=bid.decision,
        status=bid.status,
        submission_deadline=bid.submission_deadline,
        notes=bid.notes,
        tasks=[BidTaskResponse.model_validate(t) for t in tasks],
        created_at=bid.created_at,
        updated_at=bid.updated_at,
    )


@router.post("/bids", response_model=BidProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_bid_project(
    payload: BidProjectCreate,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    org_id = membership.organization_id
    if payload.opportunity_id is not None:
        opp = (
            await db.execute(
                select(Opportunity).where(
                    Opportunity.id == payload.opportunity_id,
                    Opportunity.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if opp is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Opportunity not found"
            )
    if payload.tender_document_id is not None:
        doc = (
            await db.execute(
                select(TenderDocument).where(
                    TenderDocument.id == payload.tender_document_id,
                    TenderDocument.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if doc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Tender document not found"
            )

    bid = BidProject(
        organization_id=org_id,
        opportunity_id=payload.opportunity_id,
        tender_document_id=payload.tender_document_id,
        owner_user_id=membership.user_id,
        title=payload.title.strip(),
        decision=payload.decision.value,
        status=payload.status.value,
        submission_deadline=payload.submission_deadline,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(bid)
    await db.flush()
    await record_audit_log(
        db,
        action="bid.project_created",
        actor_user_id=membership.user_id,
        organization_id=org_id,
        target_type="bid_project",
        target_id=str(bid.id),
        details={"title": bid.title, "status": bid.status},
    )
    await db.commit()
    await db.refresh(bid)
    return await _load_bid_response(db, bid)


@router.get("/bids", response_model=list[BidProjectResponse])
async def list_bid_projects(
    membership: OrganizationMember = Depends(get_current_org_membership),
    db: AsyncSession = Depends(get_db_session),
):
    bids = list(
        (
            await db.execute(
                select(BidProject)
                .where(BidProject.organization_id == membership.organization_id)
                .order_by(BidProject.updated_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [await _load_bid_response(db, b) for b in bids]


@router.patch("/bids/{bid_id}", response_model=BidProjectResponse)
async def update_bid_project(
    bid_id: uuid.UUID,
    payload: BidProjectUpdate,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    bid = (
        await db.execute(
            select(BidProject).where(
                BidProject.id == bid_id,
                BidProject.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if bid is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bid project not found")

    if payload.decision is not None:
        bid.decision = payload.decision.value
    if payload.status is not None:
        bid.status = payload.status.value
    if payload.submission_deadline is not None:
        bid.submission_deadline = payload.submission_deadline
    if payload.notes is not None:
        bid.notes = payload.notes.strip() or None

    await record_audit_log(
        db,
        action="bid.project_updated",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="bid_project",
        target_id=str(bid.id),
        details={"decision": bid.decision, "status": bid.status},
    )
    await db.commit()
    await db.refresh(bid)
    return await _load_bid_response(db, bid)


@router.post("/bids/{bid_id}/tasks", response_model=BidTaskResponse, status_code=status.HTTP_201_CREATED)
async def create_bid_task(
    bid_id: uuid.UUID,
    payload: BidTaskCreate,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    org_id = membership.organization_id
    bid = (
        await db.execute(
            select(BidProject).where(
                BidProject.id == bid_id, BidProject.organization_id == org_id
            )
        )
    ).scalar_one_or_none()
    if bid is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bid project not found")

    if payload.assignee_user_id is not None:
        member = (
            await db.execute(
                select(OrganizationMember).where(
                    OrganizationMember.organization_id == org_id,
                    OrganizationMember.user_id == payload.assignee_user_id,
                )
            )
        ).scalar_one_or_none()
        if member is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assignee is not a member of this organization",
            )

    if payload.credential_id is not None:
        cred = (
            await db.execute(
                select(Credential).where(
                    Credential.id == payload.credential_id, Credential.organization_id == org_id
                )
            )
        ).scalar_one_or_none()
        if cred is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Linked credential not found"
            )

    task = BidTask(
        organization_id=org_id,
        bid_project_id=bid.id,
        title=payload.title.strip(),
        assignee_user_id=payload.assignee_user_id,
        credential_id=payload.credential_id,
        due_date=payload.due_date,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(task)
    await db.flush()

    db.add(
        Notification(
            organization_id=org_id,
            user_id=payload.assignee_user_id,
            notification_type=NotificationType.PENDING_BID_TASK.value,
            title=f"Bid task: {task.title}",
            message=f"Added to bid project '{bid.title}'.",
            entity_type="bid_task",
            entity_id=str(task.id),
        )
    )
    await db.commit()
    await db.refresh(task)
    return BidTaskResponse.model_validate(task)


@router.patch("/bids/{bid_id}/tasks/{task_id}", response_model=BidTaskResponse)
async def update_bid_task(
    bid_id: uuid.UUID,
    task_id: uuid.UUID,
    payload: BidTaskUpdate,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    task = (
        await db.execute(
            select(BidTask).where(
                BidTask.id == task_id,
                BidTask.bid_project_id == bid_id,
                BidTask.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bid task not found")

    if payload.status is not None:
        task.status = payload.status.value
    if payload.assignee_user_id is not None:
        task.assignee_user_id = payload.assignee_user_id
    if payload.credential_id is not None:
        task.credential_id = payload.credential_id
    if payload.due_date is not None:
        task.due_date = payload.due_date
    if payload.notes is not None:
        task.notes = payload.notes.strip() or None

    await db.commit()
    await db.refresh(task)
    return BidTaskResponse.model_validate(task)


@router.delete("/bids/{bid_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bid_project(
    bid_id: uuid.UUID,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    bid = (
        await db.execute(
            select(BidProject).where(
                BidProject.id == bid_id,
                BidProject.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if bid is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bid project not found")
    await db.delete(bid)
    await db.commit()


@router.delete("/bids/{bid_id}/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bid_task(
    bid_id: uuid.UUID,
    task_id: uuid.UUID,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    task = (
        await db.execute(
            select(BidTask).where(
                BidTask.id == task_id,
                BidTask.bid_project_id == bid_id,
                BidTask.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bid task not found")
    await db.delete(task)
    await db.commit()


@router.get("/notifications", response_model=list[NotificationResponse])
async def list_notifications(
    unread_only: bool = Query(default=False),
    membership: OrganizationMember = Depends(get_current_org_membership),
    db: AsyncSession = Depends(get_db_session),
):
    stmt = select(Notification).where(Notification.organization_id == membership.organization_id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    stmt = stmt.order_by(Notification.created_at.desc()).limit(50)
    rows = (await db.execute(stmt)).scalars().all()
    return [NotificationResponse.model_validate(n) for n in rows]


@router.patch("/notifications/{notification_id}/read", response_model=NotificationResponse)
async def mark_notification_read(
    notification_id: uuid.UUID,
    membership: OrganizationMember = Depends(get_current_org_membership),
    db: AsyncSession = Depends(get_db_session),
):
    notif = (
        await db.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if notif is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    notif.is_read = True
    await db.commit()
    await db.refresh(notif)
    return NotificationResponse.model_validate(notif)


@router.post("/notifications/read-all")
async def mark_all_notifications_read(
    membership: OrganizationMember = Depends(get_current_org_membership),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, int]:
    result = await db.execute(
        update(Notification)
        .where(
            Notification.organization_id == membership.organization_id,
            Notification.is_read.is_(False),
        )
        .values(is_read=True)
    )
    await db.commit()
    return {"marked_read": int(result.rowcount or 0)}
