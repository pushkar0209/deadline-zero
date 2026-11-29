import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_org_membership, get_current_user, require_org_roles
from app.core.config import settings
from app.core.security import generate_opaque_token, hash_opaque_token
from app.db.session import get_db_session
from app.models.audit import AuditLog
from app.models.organization import (
    Organization,
    OrganizationInvitation,
    OrganizationMember,
    OrganizationRole,
)
from app.models.user import User
from app.schemas.organization import (
    AcceptInvitationRequest,
    AuditLogResponse,
    InvitationCreateRequest,
    InvitationResponse,
    MemberResponse,
    MemberRoleUpdateRequest,
    OrganizationCreateRequest,
    OrganizationResponse,
    OrganizationUpdateRequest,
)
from app.services.audit import record_audit_log
from app.services.organizations import create_organization_with_owner

router = APIRouter(prefix="/organizations", tags=["organizations"])


@router.get("", response_model=list[OrganizationResponse])
async def list_my_organizations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    stmt = (
        select(Organization, OrganizationMember.role)
        .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
        .where(
            OrganizationMember.user_id == current_user.id,
            Organization.is_active.is_(True),
        )
        .order_by(Organization.created_at.asc())
    )
    rows = (await db.execute(stmt)).all()
    return [
        OrganizationResponse(
            id=org.id,
            name=org.name,
            slug=org.slug,
            city=org.city,
            state=org.state,
            is_active=org.is_active,
            created_at=org.created_at,
            role=role,
        )
        for org, role in rows
    ]


@router.post("", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
async def create_organization(
    payload: OrganizationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    org, membership = await create_organization_with_owner(
        db,
        name=payload.name,
        owner_user_id=current_user.id,
        city=payload.city,
        state=payload.state,
    )
    await record_audit_log(
        db,
        action="organization.created",
        actor_user_id=current_user.id,
        organization_id=org.id,
        target_type="organization",
        target_id=str(org.id),
        details={"name": org.name},
    )
    await db.commit()
    await db.refresh(org)
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        city=org.city,
        state=org.state,
        is_active=org.is_active,
        created_at=org.created_at,
        role=membership.role,
    )


@router.post("/invitations/accept", response_model=OrganizationResponse)
async def accept_invitation(
    payload: AcceptInvitationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    token_hash = hash_opaque_token(payload.token)
    now = datetime.now(UTC)
    invite = (
        await db.execute(
            select(OrganizationInvitation).where(OrganizationInvitation.token_hash == token_hash)
        )
    ).scalar_one_or_none()

    if invite is None or invite.accepted_at is not None or invite.expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired invitation token",
        )

    if invite.email != current_user.email:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invitation email does not match your signed-in account",
        )

    org = (
        await db.execute(
            select(Organization).where(
                Organization.id == invite.organization_id, Organization.is_active.is_(True)
            )
        )
    ).scalar_one_or_none()
    if org is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )

    existing_member = (
        await db.execute(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == org.id,
                OrganizationMember.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()

    if existing_member is None:
        member = OrganizationMember(
            organization_id=org.id,
            user_id=current_user.id,
            role=invite.role,
        )
        db.add(member)
        assigned_role = invite.role
    else:
        assigned_role = existing_member.role

    invite.accepted_at = now
    await record_audit_log(
        db,
        action="member.invitation_accepted",
        actor_user_id=current_user.id,
        organization_id=org.id,
        target_type="organization_invitation",
        target_id=str(invite.id),
        details={"role": assigned_role},
    )
    await db.commit()

    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        city=org.city,
        state=org.state,
        is_active=org.is_active,
        created_at=org.created_at,
        role=assigned_role,
    )


@router.get("/{org_id}", response_model=OrganizationResponse)
async def get_organization(
    membership: OrganizationMember = Depends(get_current_org_membership),
    db: AsyncSession = Depends(get_db_session),
):
    org = (
        await db.execute(select(Organization).where(Organization.id == membership.organization_id))
    ).scalar_one()
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        city=org.city,
        state=org.state,
        is_active=org.is_active,
        created_at=org.created_at,
        role=membership.role,
    )


@router.patch("/{org_id}", response_model=OrganizationResponse)
async def update_organization(
    payload: OrganizationUpdateRequest,
    membership: OrganizationMember = Depends(
        require_org_roles(OrganizationRole.OWNER, OrganizationRole.ADMIN)
    ),
    db: AsyncSession = Depends(get_db_session),
):
    org = (
        await db.execute(select(Organization).where(Organization.id == membership.organization_id))
    ).scalar_one()

    updated_fields: dict[str, str | None] = {}
    if payload.name is not None:
        org.name = payload.name.strip()
        updated_fields["name"] = org.name
    if payload.city is not None:
        org.city = payload.city.strip() or None
        updated_fields["city"] = org.city
    if payload.state is not None:
        org.state = payload.state.strip() or None
        updated_fields["state"] = org.state

    await record_audit_log(
        db,
        action="organization.updated",
        actor_user_id=membership.user_id,
        organization_id=org.id,
        target_type="organization",
        target_id=str(org.id),
        details=updated_fields,
    )
    await db.commit()
    await db.refresh(org)

    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        city=org.city,
        state=org.state,
        is_active=org.is_active,
        created_at=org.created_at,
        role=membership.role,
    )


@router.get("/{org_id}/members", response_model=list[MemberResponse])
async def list_members(
    membership: OrganizationMember = Depends(get_current_org_membership),
    db: AsyncSession = Depends(get_db_session),
):
    stmt = (
        select(OrganizationMember, User)
        .join(User, User.id == OrganizationMember.user_id)
        .where(OrganizationMember.organization_id == membership.organization_id)
        .order_by(OrganizationMember.created_at.asc())
    )
    rows = (await db.execute(stmt)).all()
    return [
        MemberResponse(
            id=member.id,
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=member.role,
            created_at=member.created_at,
        )
        for member, user in rows
    ]


@router.post(
    "/{org_id}/invitations",
    response_model=InvitationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_invitation(
    payload: InvitationCreateRequest,
    membership: OrganizationMember = Depends(
        require_org_roles(OrganizationRole.OWNER, OrganizationRole.ADMIN)
    ),
    db: AsyncSession = Depends(get_db_session),
):
    if (
        payload.role == OrganizationRole.OWNER
        and membership.role != OrganizationRole.OWNER.value
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an organization owner can invite another owner",
        )

    normalized_email = payload.email.strip().lower()
    raw_token, token_hash = generate_opaque_token()
    invite = OrganizationInvitation(
        organization_id=membership.organization_id,
        email=normalized_email,
        role=payload.role.value,
        invited_by_user_id=membership.user_id,
        token_hash=token_hash,
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )
    db.add(invite)
    await db.flush()

    await record_audit_log(
        db,
        action="member.invited",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="organization_invitation",
        target_id=str(invite.id),
        details={"email": normalized_email, "role": payload.role.value},
    )
    await db.commit()
    await db.refresh(invite)

    return InvitationResponse(
        id=invite.id,
        organization_id=invite.organization_id,
        email=invite.email,
        role=invite.role,
        expires_at=invite.expires_at,
        accepted_at=invite.accepted_at,
        created_at=invite.created_at,
        invite_token=raw_token if settings.environment in {"development", "test"} else None,
    )


@router.get("/{org_id}/invitations", response_model=list[InvitationResponse])
async def list_invitations(
    membership: OrganizationMember = Depends(
        require_org_roles(OrganizationRole.OWNER, OrganizationRole.ADMIN)
    ),
    db: AsyncSession = Depends(get_db_session),
):
    stmt = (
        select(OrganizationInvitation)
        .where(OrganizationInvitation.organization_id == membership.organization_id)
        .order_by(OrganizationInvitation.created_at.desc())
    )
    invites = (await db.execute(stmt)).scalars().all()
    return [InvitationResponse.model_validate(inv) for inv in invites]


@router.patch("/{org_id}/members/{member_id}", response_model=MemberResponse)
async def update_member_role(
    member_id: uuid.UUID,
    payload: MemberRoleUpdateRequest,
    membership: OrganizationMember = Depends(
        require_org_roles(OrganizationRole.OWNER, OrganizationRole.ADMIN)
    ),
    db: AsyncSession = Depends(get_db_session),
):
    target_row = (
        await db.execute(
            select(OrganizationMember, User)
            .join(User, User.id == OrganizationMember.user_id)
            .where(
                OrganizationMember.id == member_id,
                OrganizationMember.organization_id == membership.organization_id,
            )
        )
    ).first()
    if target_row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")

    target_member, target_user = target_row

    if (
        OrganizationRole.OWNER.value in (target_member.role, payload.role.value)
        and membership.role != OrganizationRole.OWNER.value
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an organization owner can modify owner roles",
        )

    if (
        target_member.role == OrganizationRole.OWNER.value
        and payload.role != OrganizationRole.OWNER
    ):
        owner_count = (
            await db.execute(
                select(func.count(OrganizationMember.id)).where(
                    OrganizationMember.organization_id == membership.organization_id,
                    OrganizationMember.role == OrganizationRole.OWNER.value,
                )
            )
        ).scalar_one()
        if owner_count <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Organization must retain at least one owner",
            )

    previous_role = target_member.role
    target_member.role = payload.role.value
    await record_audit_log(
        db,
        action="member.role_updated",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="organization_member",
        target_id=str(target_member.id),
        details={"previous_role": previous_role, "new_role": target_member.role},
    )
    await db.commit()
    await db.refresh(target_member)

    return MemberResponse(
        id=target_member.id,
        user_id=target_user.id,
        email=target_user.email,
        full_name=target_user.full_name,
        role=target_member.role,
        created_at=target_member.created_at,
    )


@router.delete("/{org_id}/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    member_id: uuid.UUID,
    membership: OrganizationMember = Depends(
        require_org_roles(OrganizationRole.OWNER, OrganizationRole.ADMIN)
    ),
    db: AsyncSession = Depends(get_db_session),
):
    target_member = (
        await db.execute(
            select(OrganizationMember).where(
                OrganizationMember.id == member_id,
                OrganizationMember.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if target_member is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")

    if (
        target_member.role == OrganizationRole.OWNER.value
        and membership.role != OrganizationRole.OWNER.value
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an organization owner can remove another owner",
        )

    if target_member.role == OrganizationRole.OWNER.value:
        owner_count = (
            await db.execute(
                select(func.count(OrganizationMember.id)).where(
                    OrganizationMember.organization_id == membership.organization_id,
                    OrganizationMember.role == OrganizationRole.OWNER.value,
                )
            )
        ).scalar_one()
        if owner_count <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Organization must retain at least one owner",
            )

    await record_audit_log(
        db,
        action="member.removed",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="organization_member",
        target_id=str(target_member.id),
        details={"removed_user_id": str(target_member.user_id)},
    )
    await db.delete(target_member)
    await db.commit()


@router.get("/{org_id}/audit-logs", response_model=list[AuditLogResponse])
async def list_audit_logs(
    membership: OrganizationMember = Depends(
        require_org_roles(OrganizationRole.OWNER, OrganizationRole.ADMIN)
    ),
    db: AsyncSession = Depends(get_db_session),
):
    stmt = (
        select(AuditLog)
        .where(AuditLog.organization_id == membership.organization_id)
        .order_by(AuditLog.created_at.desc())
        .limit(100)
    )
    logs = (await db.execute(stmt)).scalars().all()
    return [AuditLogResponse.model_validate(entry) for entry in logs]
