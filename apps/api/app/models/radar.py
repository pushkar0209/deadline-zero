import uuid
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    return datetime.now(UTC)


class OpportunityStatus(StrEnum):
    LIVE = "live"
    CORRIGENDUM_ISSUED = "corrigendum_issued"
    CLOSING_SOON = "closing_soon"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class OpportunityVerificationStatus(StrEnum):
    UNVERIFIED = "unverified"
    SOURCE_CHECKED = "source_checked"
    VERIFIED = "verified"
    NEEDS_REVIEW = "needs_review"
    EXPIRED = "expired"
    REMOVED = "removed"


class WorkMode(StrEnum):
    REMOTE = "remote"
    ONSITE = "onsite"
    HYBRID = "hybrid"


class ProcurementSource(Base):
    __tablename__ = "procurement_sources"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    portal_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    jurisdiction: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_official: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class Opportunity(Base):
    __tablename__ = "opportunities"
    __table_args__ = (
        UniqueConstraint("organization_id", "external_reference", name="uq_opp_org_ext_ref"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("procurement_sources.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    student_source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("opportunity_sources.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("opportunity_categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    external_reference: Mapped[str] = mapped_column(String(160), nullable=False)
    title: Mapped[str] = mapped_column(String(320), nullable=False)
    category: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    issuing_authority: Mapped[str] = mapped_column(String(240), nullable=False)
    state: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    location: Mapped[str | None] = mapped_column(String(160), nullable=True)
    work_mode: Mapped[str] = mapped_column(
        String(24), default=WorkMode.REMOTE.value, nullable=False, index=True
    )
    original_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    official_apply_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    application_open_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submission_deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    last_checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    estimated_value_inr: Mapped[Decimal | None] = mapped_column(Numeric(16, 2), nullable=True)
    stipend_min_inr: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    stipend_max_inr: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    prize_amount_inr: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    registration_fee_inr: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    tender_status: Mapped[str] = mapped_column(
        String(32), default=OpportunityStatus.LIVE.value, nullable=False, index=True
    )
    verification_status: Mapped[str] = mapped_column(
        String(24), default=OpportunityVerificationStatus.UNVERIFIED.value, nullable=False, index=True
    )
    freshness_score: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    is_verified_source: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_open_to_all: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    popularity_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    tender_document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tender_documents.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    corrigenda = relationship(
        "Corrigendum",
        back_populates="opportunity",
        cascade="all, delete-orphan",
        order_by="Corrigendum.issued_at.desc()",
    )


class Corrigendum(Base):
    __tablename__ = "corrigenda"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    opportunity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("opportunities.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    new_submission_deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    opportunity = relationship("Opportunity", back_populates="corrigenda")
