import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=8, max_length=128)
    organization_name: str | None = Field(default=None, min_length=2, max_length=200)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class PasswordResetRequestBody(BaseModel):
    email: EmailStr


class PasswordResetConfirmBody(BaseModel):
    token: str = Field(min_length=10)
    new_password: str = Field(min_length=8, max_length=128)


class UserSummary(BaseModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str = "student"
    is_verified: bool = False
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class MembershipSummary(BaseModel):
    organization_id: uuid.UUID
    organization_name: str
    organization_slug: str
    role: str


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserSummary
    memberships: list[MembershipSummary] = Field(default_factory=list)


class MeResponse(BaseModel):
    user: UserSummary
    memberships: list[MembershipSummary]


class PasswordResetRequestResponse(BaseModel):
    message: str
    reset_token: str | None = None
