import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.tender import ReviewStatus


class TenderDocumentPageResponse(BaseModel):
    id: uuid.UUID
    page_number: int
    text_content: str
    char_count: int
    is_scanned_candidate: bool

    model_config = {"from_attributes": True}


class TenderRequirementResponse(BaseModel):
    id: uuid.UUID
    tender_document_id: uuid.UUID
    category: str
    title: str
    requirement_text: str
    is_mandatory: bool
    page_number: int
    source_excerpt: str
    extraction_confidence: float
    review_status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class TenderRequirementReviewUpdate(BaseModel):
    review_status: ReviewStatus


class TenderDocumentSummaryResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    title: str | None
    tender_reference: str | None
    issuing_authority: str | None
    original_filename: str
    file_hash: str
    file_size_bytes: int
    page_count: int
    extraction_status: str
    ocr_required: bool
    original_source_url: str | None
    requirements_count: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


class TenderDocumentDetailResponse(TenderDocumentSummaryResponse):
    pages: list[TenderDocumentPageResponse]
    requirements: list[TenderRequirementResponse]
