import uuid
from datetime import datetime

from pydantic import BaseModel, Field, model_validator

from app.models.intelligence import EligibilityStatus

ADVISORY_DISCLAIMER = (
    "Advisory intelligence only. DEADLINE ZERO does not issue legally binding eligibility "
    "certificates or guarantee tender qualification. Always verify against original tender documents."
)


class ScoringWeights(BaseModel):
    technical: float = Field(default=30.0, ge=0, le=100)
    experience: float = Field(default=25.0, ge=0, le=100)
    scope: float = Field(default=20.0, ge=0, le=100)
    financial: float = Field(default=15.0, ge=0, le=100)
    geographic: float = Field(default=10.0, ge=0, le=100)

    @model_validator(mode="after")
    def validate_sum(self) -> "ScoringWeights":
        total = self.technical + self.experience + self.scope + self.financial + self.geographic
        if abs(total - 100.0) > 0.01:
            raise ValueError(f"Scoring weights must sum to 100 (got {total})")
        return self


class EvaluateTenderRequest(BaseModel):
    weights: ScoringWeights | None = None


class EligibilityAssessmentUpdateRequest(BaseModel):
    human_status: EligibilityStatus | None = None
    human_notes: str | None = Field(default=None, max_length=2000)


class MatchScoreResponse(BaseModel):
    id: uuid.UUID
    tender_document_id: uuid.UUID
    overall_score: float
    technical_score: float
    experience_score: float
    scope_score: float
    financial_score: float
    geographic_score: float
    weights_json: dict
    matching_evidence: list[str]
    missing_information: list[str]
    qualification_gaps: list[str]
    updated_at: datetime

    model_config = {"from_attributes": True}


class EligibilityAssessmentResponse(BaseModel):
    id: uuid.UUID
    tender_document_id: uuid.UUID
    tender_requirement_id: uuid.UUID
    category: str | None = None
    requirement_title: str | None = None
    is_mandatory: bool = True
    status: str
    human_status: str | None
    human_notes: str | None
    effective_status: str
    page_number: int
    source_excerpt: str
    company_evidence_summary: str
    calculation_detail: str | None
    explanation: str
    corrective_action: str
    updated_at: datetime


class BidReadinessReportResponse(BaseModel):
    tender_id: uuid.UUID
    tender_title: str | None
    tender_reference: str | None
    disclaimer: str = ADVISORY_DISCLAIMER
    match: MatchScoreResponse
    assessments: list[EligibilityAssessmentResponse]
    status_counts: dict[str, int]
