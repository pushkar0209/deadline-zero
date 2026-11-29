import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.models.organization import OrganizationRole


class OrganizationCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    city: str | None = Field(default=None, max_length=120)
    state: str | None = Field(default=None, max_length=120)


class OrganizationUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    city: str | None = Field(default=None, max_length=120)
    state: str | None = Field(default=None, max_length=120)


class OrganizationResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    city: str | None
    state: str | None
    is_active: bool
    created_at: datetime
    role: str | None = None

    model_config = {"from_attributes": True}


class MemberResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    created_at: datetime


class MemberRoleUpdateRequest(BaseModel):
    role: OrganizationRole


class InvitationCreateRequest(BaseModel):
    email: EmailStr
    role: OrganizationRole = OrganizationRole.VIEWER


class InvitationResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    email: EmailStr
    role: str
    expires_at: datetime
    accepted_at: datetime | None
    created_at: datetime
    invite_token: str | None = None

    model_config = {"from_attributes": True}


class AcceptInvitationRequest(BaseModel):
    token: str = Field(min_length=10)


class AuditLogResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID | None
    actor_user_id: uuid.UUID | None
    action: str
    target_type: str | None
    target_id: str | None
    details: dict | None
    created_at: datetime

    model_config = {"from_attributes": True}
