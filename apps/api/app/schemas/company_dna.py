import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.company_dna import EvidenceStatus


class CompanyProfileUpsert(BaseModel):
    registered_name: str = Field(min_length=2, max_length=240)
    website: str | None = Field(default=None, max_length=320)
    registration_number: str | None = Field(default=None, max_length=120)
    gstin: str | None = Field(default=None, max_length=32)
    pan: str | None = Field(default=None, max_length=16)
    registered_office: str | None = Field(default=None, max_length=1000)
    incorporation_year: int | None = Field(default=None, ge=1900, le=2100)
    employee_strength: int | None = Field(default=None, ge=1, le=1000000)
    company_size: str | None = Field(default=None, max_length=64)


class CompanyProfileResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    registered_name: str
    website: str | None
    registration_number: str | None
    gstin: str | None
    pan: str | None
    registered_office: str | None
    incorporation_year: int | None
    employee_strength: int | None
    company_size: str | None
    updated_at: datetime

    model_config = {"from_attributes": True}


class CompanyServiceCreate(BaseModel):
    category: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    experience_years: int | None = Field(default=None, ge=0, le=100)
    evidence_status: EvidenceStatus = EvidenceStatus.SELF_DECLARED


class CompanyServiceResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    category: str
    description: str | None
    experience_years: int | None
    evidence_status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class CompanyFinancialCreate(BaseModel):
    financial_year: str = Field(min_length=4, max_length=16)
    annual_turnover_inr: Decimal = Field(ge=0)
    net_worth_inr: Decimal | None = Field(default=None)
    audited_statement_available: bool = False
    evidence_status: EvidenceStatus = EvidenceStatus.SELF_DECLARED


class CompanyFinancialResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    financial_year: str
    annual_turnover_inr: Decimal
    net_worth_inr: Decimal | None
    audited_statement_available: bool
    evidence_status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class CompanyProjectCreate(BaseModel):
    title: str = Field(min_length=2, max_length=240)
    client_name: str = Field(min_length=2, max_length=200)
    client_category: str = Field(min_length=2, max_length=80)
    contract_value_inr: Decimal | None = Field(default=None, ge=0)
    duration_months: int | None = Field(default=None, ge=1, le=240)
    technologies_used: str | None = Field(default=None, max_length=1000)
    scope_of_work: str | None = Field(default=None, max_length=4000)
    completion_status: str = Field(default="completed", max_length=32)
    has_work_order: bool = False
    has_completion_certificate: bool = False
    evidence_status: EvidenceStatus = EvidenceStatus.SELF_DECLARED


class CompanyProjectResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    title: str
    client_name: str
    client_category: str
    contract_value_inr: Decimal | None
    duration_months: int | None
    technologies_used: str | None
    scope_of_work: str | None
    completion_status: str
    has_work_order: bool
    has_completion_certificate: bool
    evidence_status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class CompanyCertificationCreate(BaseModel):
    certification_type: str = Field(min_length=2, max_length=120)
    issuer: str | None = Field(default=None, max_length=200)
    certificate_number: str | None = Field(default=None, max_length=120)
    issued_date: date | None = None
    expiry_date: date | None = None
    evidence_status: EvidenceStatus = EvidenceStatus.SELF_DECLARED


class CompanyCertificationResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    certification_type: str
    issuer: str | None
    certificate_number: str | None
    issued_date: date | None
    expiry_date: date | None
    evidence_status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class EvidenceStatusUpdate(BaseModel):
    evidence_status: EvidenceStatus


class CompanyDnaSummary(BaseModel):
    completeness_percent: int
    average_annual_turnover_inr: Decimal | None
    turnover_years_count: int
    verified_items_count: int
    self_declared_items_count: int


class CompanyDnaResponse(BaseModel):
    profile: CompanyProfileResponse | None
    services: list[CompanyServiceResponse]
    financials: list[CompanyFinancialResponse]
    projects: list[CompanyProjectResponse]
    certifications: list[CompanyCertificationResponse]
    summary: CompanyDnaSummary
