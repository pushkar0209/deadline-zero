import re
import secrets
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Organization, OrganizationMember, OrganizationRole
from app.schemas.auth import MembershipSummary


def slugify_org_name(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    base = base[:80] if base else "org"
    suffix = secrets.token_hex(3)
    return f"{base}-{suffix}"


async def create_organization_with_owner(
    db: AsyncSession,
    *,
    name: str,
    owner_user_id: uuid.UUID,
    city: str | None = None,
    state: str | None = None,
) -> tuple[Organization, OrganizationMember]:
    org = Organization(
        name=name.strip(),
        slug=slugify_org_name(name),
        city=city.strip() if city else None,
        state=state.strip() if state else None,
    )
    db.add(org)
    await db.flush()

    membership = OrganizationMember(
        organization_id=org.id,
        user_id=owner_user_id,
        role=OrganizationRole.OWNER.value,
    )
    db.add(membership)
    await db.flush()
    return org, membership


async def list_user_memberships(db: AsyncSession, user_id: uuid.UUID) -> list[MembershipSummary]:
    stmt = (
        select(OrganizationMember, Organization)
        .join(Organization, Organization.id == OrganizationMember.organization_id)
        .where(
            OrganizationMember.user_id == user_id,
            Organization.is_active.is_(True),
        )
        .order_by(Organization.created_at.asc())
    )
    rows = (await db.execute(stmt)).all()
    return [
        MembershipSummary(
            organization_id=org.id,
            organization_name=org.name,
            organization_slug=org.slug,
            role=member.role,
        )
        for member, org in rows
    ]
