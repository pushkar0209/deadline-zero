import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    return datetime.now(UTC)


class ExtractionStatus(StrEnum):
    PENDING = "pending"
    EXTRACTED = "extracted"
    OCR_REQUIRED = "ocr_required"
    FAILED = "failed"


class RequirementCategory(StrEnum):
    TENDER_ID = "tender_id"
    ISSUING_AUTHORITY = "issuing_authority"
    SCOPE = "scope"
    TECHNICAL = "technical"
    FINANCIAL = "financial"
    EXPERIENCE = "experience"
    CERTIFICATION = "certification"
    EMD = "emd"
    SECURITY = "security"
    DEADLINE = "deadline"
    DOCUMENTS = "documents"
    EVALUATION = "evaluation"
    CONTRACT = "contract"


class ReviewStatus(StrEnum):
    PENDING_REVIEW = "pending_review"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


class TenderDocument(Base):
    __tablename__ = "tender_documents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str | None] = mapped_column(String(300), nullable=True)
    tender_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    issuing_authority: Mapped[str | None] = mapped_column(String(240), nullable=True)
    original_filename: Mapped[str] = mapped_column(String(320), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extraction_status: Mapped[str] = mapped_column(
        String(32), default=ExtractionStatus.PENDING.value, nullable=False
    )
    ocr_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    original_source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    pages = relationship(
        "TenderDocumentPage",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="TenderDocumentPage.page_number",
    )
    requirements = relationship(
        "TenderRequirement",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="TenderRequirement.page_number",
    )


class TenderDocumentPage(Base):
    __tablename__ = "tender_document_pages"
    __table_args__ = (
        UniqueConstraint("tender_document_id", "page_number", name="uq_tender_doc_page"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tender_document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tender_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    text_content: Mapped[str] = mapped_column(Text, default="", nullable=False)
    char_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_scanned_candidate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    document = relationship("TenderDocument", back_populates="pages")


class TenderRequirement(Base):
    __tablename__ = "tender_requirements"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tender_document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tender_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    requirement_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    source_excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    extraction_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    review_status: Mapped[str] = mapped_column(
        String(32), default=ReviewStatus.PENDING_REVIEW.value, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    document = relationship("TenderDocument", back_populates="requirements")
