import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.radar import OpportunityStatus, OpportunityVerificationStatus, WorkMode


class OpportunityCategoryResponse(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    description: str | None = None

    model_config = {"from_attributes": True}


class OpportunitySkillSchema(BaseModel):
    skill_name: str = Field(min_length=1, max_length=120)
    is_mandatory: bool = True


class OpportunityEligibilitySchema(BaseModel):
    eligible_degrees: list[str] = Field(default_factory=list)
    eligible_branches: list[str] = Field(default_factory=list)
    eligible_years: list[int] = Field(default_factory=list)
    eligible_graduation_years: list[int] = Field(default_factory=list)
    eligible_universities: list[str] = Field(default_factory=list)
    eligible_colleges: list[str] = Field(default_factory=list)
    min_cgpa: float | None = None
    max_active_backlogs: int | None = None
    experience_required: str | None = None
    eligibility_notes: str | None = None


class OpportunityCreateRequest(BaseModel):
    external_reference: str = Field(min_length=2, max_length=160)
    title: str = Field(min_length=3, max_length=320)
    category: str = Field(min_length=2, max_length=120)
    issuing_authority: str = Field(min_length=2, max_length=240)
    location: str | None = Field(default=None, max_length=160)
    state: str | None = Field(default=None, max_length=120)
    work_mode: WorkMode = WorkMode.REMOTE
    original_url: str = Field(min_length=8, max_length=1000)
    official_apply_url: str | None = Field(default=None, max_length=1000)
    application_open_at: datetime | None = None
    submission_deadline: datetime | None = None
    stipend_min_inr: Decimal | None = Field(default=None, ge=0)
    stipend_max_inr: Decimal | None = Field(default=None, ge=0)
    prize_amount_inr: Decimal | None = Field(default=None, ge=0)
    registration_fee_inr: Decimal | None = Field(default=None, ge=0)
    is_open_to_all: bool = False
    verification_status: OpportunityVerificationStatus = OpportunityVerificationStatus.UNVERIFIED
    summary: str | None = None
    metadata_json: dict | None = None
    skills: list[OpportunitySkillSchema] = Field(default_factory=list)
    eligibility: OpportunityEligibilitySchema | None = None


class OpportunityItemResponse(BaseModel):
    id: uuid.UUID
    external_reference: str
    title: str
    category: str
    issuing_authority: str
    location: str | None
    state: str | None
    work_mode: str
    original_url: str
    official_apply_url: str | None
    application_open_at: datetime | None
    published_at: datetime | None
    submission_deadline: datetime | None
    last_checked_at: datetime
    stipend_min_inr: Decimal | None
    stipend_max_inr: Decimal | None
    prize_amount_inr: Decimal | None
    registration_fee_inr: Decimal | None
    tender_status: OpportunityStatus | str
    verification_status: OpportunityVerificationStatus | str
    is_open_to_all: bool
    popularity_count: int
    summary: str | None
    metadata_json: dict | None = None
    skills: list[OpportunitySkillSchema] = Field(default_factory=list)
    eligibility: OpportunityEligibilitySchema | None = None
    is_saved: bool = False
    created_at: datetime
