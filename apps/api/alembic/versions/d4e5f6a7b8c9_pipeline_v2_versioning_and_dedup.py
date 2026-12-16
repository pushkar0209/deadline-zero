"""pipeline v2 versioning and dedup

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-12-16 12:15:00.000000
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "d4e5f6a7b8c9"
down_revision = "c3d4e5f6a7b8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("opportunity_sources", sa.Column("etag", sa.String(255), nullable=True))
    op.add_column("opportunity_sources", sa.Column("last_modified", sa.String(255), nullable=True))
    op.add_column(
        "opportunity_sources",
        sa.Column("consecutive_failures", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "opportunity_sources",
        sa.Column("circuit_open_until", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "opportunity_raw_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("opportunity_sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("external_id", sa.String(160), nullable=False),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("raw_payload", sa.JSON(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("source_id", "external_id", name="uq_raw_source_ext"),
    )
    op.create_index("ix_opportunity_raw_records_source_id", "opportunity_raw_records", ["source_id"])

    op.create_table(
        "opportunity_source_references",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("opportunities.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("opportunity_sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("external_id", sa.String(160), nullable=False),
        sa.Column("source_url", sa.String(1000), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("opportunity_id", "source_id", name="uq_opp_source_ref"),
    )
    op.create_index("ix_opportunity_source_references_opportunity_id", "opportunity_source_references", ["opportunity_id"])

    op.create_table(
        "opportunity_changes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("opportunities.id", ondelete="CASCADE"), nullable=False),
        sa.Column("changed_fields", sa.JSON(), nullable=False),
        sa.Column("previous_values", sa.JSON(), nullable=False),
        sa.Column("new_values", sa.JSON(), nullable=False),
        sa.Column("change_summary", sa.Text(), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_opportunity_changes_opportunity_id", "opportunity_changes", ["opportunity_id"])

    op.create_table(
        "opportunity_duplicates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("canonical_opportunity_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("opportunities.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("opportunity_sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("duplicate_external_id", sa.String(160), nullable=False),
        sa.Column("duplicate_title", sa.String(320), nullable=False),
        sa.Column("duplicate_url", sa.String(1000), nullable=False),
        sa.Column("similarity_score", sa.Float(), nullable=False),
        sa.Column("status", sa.String(24), server_default="pending", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_opportunity_duplicates_canonical_opportunity_id", "opportunity_duplicates", ["canonical_opportunity_id"])

    op.create_table(
        "ingestion_errors",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("opportunity_sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("ingestion_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("stage", sa.String(48), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=False),
        sa.Column("payload_snippet", sa.JSON(), nullable=False),
        sa.Column("retry_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("resolved", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ingestion_errors_source_id", "ingestion_errors", ["source_id"])


def downgrade() -> None:
    for tbl in (
        "ingestion_errors",
        "opportunity_duplicates",
        "opportunity_changes",
        "opportunity_source_references",
        "opportunity_raw_records",
    ):
        op.drop_table(tbl)
    op.drop_column("opportunity_sources", "circuit_open_until")
    op.drop_column("opportunity_sources", "consecutive_failures")
    op.drop_column("opportunity_sources", "last_modified")
    op.drop_column("opportunity_sources", "etag")
