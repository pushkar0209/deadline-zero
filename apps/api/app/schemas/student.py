import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.student import DocumentType, SkillCategory


class StudentProfileUpdate(BaseModel):
    headline: str | None = Field(default=None, max_length=200)
    bio: str | None = Field(default=None, max_length=2000)
    current_location: str | None = Field(default=None, max_length=160)
    preferred_locations: list[str] = Field(default_factory=list)
    github_url: str | None = Field(default=None, max_length=500)
    linkedin_url: str | None = Field(default=None, max_length=500)
    portfolio_url: str | None = Field(default=None, max_length=500)
    onboarding_completed: bool | None = None


class StudentProfileResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    headline: str | None
    bio: str | None
    current_location: str | None
    preferred_locations: list[str]
    github_url: str | None
    linkedin_url: str | None
    portfolio_url: str | None
    onboarding_completed: bool
    completeness_score: int
    updated_at: datetime

    model_config = {"from_attributes": True}


class AcademicProfileUpdate(BaseModel):
    college_name: str | None = Field(default=None, max_length=240)
    university: str | None = Field(default=None, max_length=240)
    degree: str | None = Field(default=None, max_length=80)
    branch: str | None = Field(default=None, max_length=120)
    current_year: int | None = Field(default=None, ge=1, le=6)
    current_semester: int | None = Field(default=None, ge=1, le=12)
    graduation_year: int | None = Field(default=None, ge=2020, le=2035)
    cgpa_or_percentage: float | None = Field(default=None, ge=0.0, le=100.0)
    grading_scale: str = Field(default="cgpa_10", max_length=16)
    active_backlogs: int = Field(default=0, ge=0, le=20)


class AcademicProfileResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    college_name: str | None
    university: str | None
    degree: str | None
    branch: str | None
    current_year: int | None
    current_semester: int | None
    graduation_year: int | None
    cgpa_or_percentage: float | None
    grading_scale: str
    active_backlogs: int
    updated_at: datetime

    model_config = {"from_attributes": True}


class StudentSkillCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category: SkillCategory = SkillCategory.LANGUAGE
    proficiency: str = Field(default="intermediate", max_length=32)
    years_experience: float | None = Field(default=None, ge=0.0, le=20.0)


class StudentSkillResponse(BaseModel):
    id: uuid.UUID
    name: str
    category: str
    proficiency: str
    years_experience: float | None
    created_at: datetime

    model_config = {"from_attributes": True}


class CareerPreferenceUpdate(BaseModel):
    interests: list[str] = Field(default_factory=list)
    preferred_opportunity_types: list[str] = Field(default_factory=list)
    preferred_work_modes: list[str] = Field(default_factory=list)
    min_stipend_inr: int | None = Field(default=None, ge=0)
    open_to_relocation: bool = True
    notification_daily_digest: bool = True
    notification_weekly_summary: bool = True
    deadline_alert_days: int = Field(default=3, ge=1, le=30)


class CareerPreferenceResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    interests: list[str]
    preferred_opportunity_types: list[str]
    preferred_work_modes: list[str]
    min_stipend_inr: int | None
    open_to_relocation: bool
    notification_daily_digest: bool
    notification_weekly_summary: bool
    deadline_alert_days: int
    updated_at: datetime

    model_config = {"from_attributes": True}


class StudentDocumentResponse(BaseModel):
    id: uuid.UUID
    doc_type: DocumentType | str
    title: str
    original_filename: str | None
    file_hash: str | None
    file_size_bytes: int | None
    content_type: str | None
    external_url: str | None
    is_primary: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class StudentOnboardingRequest(BaseModel):
    profile: StudentProfileUpdate
    academic: AcademicProfileUpdate
    preferences: CareerPreferenceUpdate
    skills: list[StudentSkillCreate] = Field(default_factory=list)


class StudentFullProfileResponse(BaseModel):
    user_id: uuid.UUID
    full_name: str
    email: str
    role: str
    completeness_score: int
    missing_sections: list[str]
    profile: StudentProfileResponse
    academic: AcademicProfileResponse
    preferences: CareerPreferenceResponse
    skills: list[StudentSkillResponse]
    documents: list[StudentDocumentResponse]
