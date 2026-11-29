import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.radar import OpportunityStatus


class ProcurementSourceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    portal_url: str = Field(min_length=8, max_length=1000)
    jurisdiction: str | None = Field(default=None, max_length=120)
    is_official: bool = True


class ProcurementSourceResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    portal_url: str
    jurisdiction: str | None
    is_official: bool
    is_active: bool
    last_checked_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class CorrigendumCreate(BaseModel):
    title: str = Field(min_length=2, max_length=240)
    summary: str = Field(min_length=2, max_length=4000)
    source_url: str | None = Field(default=None, max_length=1000)
    new_submission_deadline: datetime | None = None


class CorrigendumResponse(BaseModel):
    id: uuid.UUID
    opportunity_id: uuid.UUID
    title: str
    summary: str
    source_url: str | None
    new_submission_deadline: datetime | None
    issued_at: datetime

    model_config = {"from_attributes": True}


class OpportunityCreate(BaseModel):
    source_id: uuid.UUID
    external_reference: str = Field(min_length=2, max_length=160)
    title: str = Field(min_length=2, max_length=320)
    category: str = Field(min_length=2, max_length=120)
    issuing_authority: str = Field(min_length=2, max_length=240)
    state: str | None = Field(default=None, max_length=120)
    location: str | None = Field(default=None, max_length=160)
    original_url: str = Field(min_length=8, max_length=1000)
    published_at: datetime | None = None
    submission_deadline: datetime | None = None
    estimated_value_inr: Decimal | None = Field(default=None, ge=0)
    summary: str | None = Field(default=None, max_length=4000)
    tender_document_id: uuid.UUID | None = None


class OpportunityResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    source_id: uuid.UUID
    external_reference: str
    title: str
    category: str
    issuing_authority: str
    state: str | None
    location: str | None
    original_url: str
    published_at: datetime | None
    submission_deadline: datetime | None
    last_checked_at: datetime
    estimated_value_inr: Decimal | None
    tender_status: OpportunityStatus | str
    is_verified_source: bool
    summary: str | None
    tender_document_id: uuid.UUID | None
    corrigenda: list[CorrigendumResponse] = []
    created_at: datetime

    model_config = {"from_attributes": True}
