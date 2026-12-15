"""phase_2_student_platform_foundation

Revision ID: a1b2c3d4e5f6
Revises: f2d737b4dd56
Create Date: 2026-12-15 11:20:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "a1b2c3d4e5f6"
down_revision: str | Sequence[str] | None = "f2d737b4dd56"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Users & Admin Users
    op.add_column(
        "users",
        sa.Column("role", sa.String(length=24), server_default="student", nullable=False),
    )
    op.add_column(
        "users",
        sa.Column("is_verified", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_index(op.f("ix_users_role"), "users", ["role"], unique=False)

    op.create_table(
        "admin_users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("admin_level", sa.String(length=32), nullable=False),
        sa.Column("granted_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["granted_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )

    # 2. Student Profiles, Academics, Skills, Preferences, Documents
    op.create_table(
        "student_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("headline", sa.String(length=200), nullable=True),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column("current_location", sa.String(length=160), nullable=True),
        sa.Column("preferred_locations", sa.JSON(), nullable=False),
        sa.Column("github_url", sa.String(length=500), nullable=True),
        sa.Column("linkedin_url", sa.String(length=500), nullable=True),
        sa.Column("portfolio_url", sa.String(length=500), nullable=True),
        sa.Column("onboarding_completed", sa.Boolean(), nullable=False),
        sa.Column("completeness_score", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index(op.f("ix_student_profiles_user_id"), "student_profiles", ["user_id"], unique=True)

    op.create_table(
        "academic_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("college_name", sa.String(length=240), nullable=True),
        sa.Column("university", sa.String(length=240), nullable=True),
        sa.Column("degree", sa.String(length=80), nullable=True),
        sa.Column("branch", sa.String(length=120), nullable=True),
        sa.Column("current_year", sa.Integer(), nullable=True),
        sa.Column("current_semester", sa.Integer(), nullable=True),
        sa.Column("graduation_year", sa.Integer(), nullable=True),
        sa.Column("cgpa_or_percentage", sa.Float(), nullable=True),
        sa.Column("grading_scale", sa.String(length=16), nullable=False),
        sa.Column("active_backlogs", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index(op.f("ix_academic_profiles_branch"), "academic_profiles", ["branch"], unique=False)
    op.create_index(op.f("ix_academic_profiles_current_year"), "academic_profiles", ["current_year"], unique=False)
    op.create_index(op.f("ix_academic_profiles_degree"), "academic_profiles", ["degree"], unique=False)
    op.create_index(op.f("ix_academic_profiles_graduation_year"), "academic_profiles", ["graduation_year"], unique=False)
    op.create_index(op.f("ix_academic_profiles_user_id"), "academic_profiles", ["user_id"], unique=True)

    op.create_table(
        "student_skills",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("proficiency", sa.String(length=32), nullable=False),
        sa.Column("years_experience", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_student_skills_name"), "student_skills", ["name"], unique=False)
    op.create_index(op.f("ix_student_skills_user_id"), "student_skills", ["user_id"], unique=False)

    op.create_table(
        "career_preferences",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("interests", sa.JSON(), nullable=False),
        sa.Column("preferred_opportunity_types", sa.JSON(), nullable=False),
        sa.Column("preferred_work_modes", sa.JSON(), nullable=False),
        sa.Column("min_stipend_inr", sa.Integer(), nullable=True),
        sa.Column("open_to_relocation", sa.Boolean(), nullable=False),
        sa.Column("notification_daily_digest", sa.Boolean(), nullable=False),
        sa.Column("notification_weekly_summary", sa.Boolean(), nullable=False),
        sa.Column("deadline_alert_days", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index(op.f("ix_career_preferences_user_id"), "career_preferences", ["user_id"], unique=True)

    op.create_table(
        "student_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("doc_type", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("original_filename", sa.String(length=320), nullable=True),
        sa.Column("storage_path", sa.String(length=512), nullable=True),
        sa.Column("file_hash", sa.String(length=64), nullable=True),
        sa.Column("file_size_bytes", sa.Integer(), nullable=True),
        sa.Column("content_type", sa.String(length=120), nullable=True),
        sa.Column("external_url", sa.String(length=1000), nullable=True),
        sa.Column("is_primary", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_student_documents_doc_type"), "student_documents", ["doc_type"], unique=False)
    op.create_index(op.f("ix_student_documents_user_id"), "student_documents", ["user_id"], unique=False)

    # 3. Opportunity Categories & Sources
    op.create_table(
        "opportunity_categories",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index(op.f("ix_opportunity_categories_slug"), "opportunity_categories", ["slug"], unique=True)

    op.create_table(
        "opportunity_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("source_type", sa.String(length=64), nullable=False),
        sa.Column("base_url", sa.String(length=1000), nullable=False),
        sa.Column("feed_url", sa.String(length=1000), nullable=True),
        sa.Column("is_official", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("robots_checked", sa.Boolean(), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_status", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    # 4. Expand existing opportunities table safely
    op.alter_column("opportunities", "organization_id", existing_type=postgresql.UUID(as_uuid=True), nullable=True)
    op.alter_column("opportunities", "source_id", existing_type=postgresql.UUID(as_uuid=True), nullable=True)
    op.add_column("opportunities", sa.Column("student_source_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("opportunities", sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("opportunities", sa.Column("work_mode", sa.String(length=24), server_default="remote", nullable=False))
    op.add_column("opportunities", sa.Column("official_apply_url", sa.String(length=1000), nullable=True))
    op.add_column("opportunities", sa.Column("application_open_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("opportunities", sa.Column("stipend_min_inr", sa.Numeric(precision=14, scale=2), nullable=True))
    op.add_column("opportunities", sa.Column("stipend_max_inr", sa.Numeric(precision=14, scale=2), nullable=True))
    op.add_column("opportunities", sa.Column("prize_amount_inr", sa.Numeric(precision=14, scale=2), nullable=True))
    op.add_column("opportunities", sa.Column("registration_fee_inr", sa.Numeric(precision=12, scale=2), nullable=True))
    op.add_column("opportunities", sa.Column("verification_status", sa.String(length=24), server_default="unverified", nullable=False))
    op.add_column("opportunities", sa.Column("is_open_to_all", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("opportunities", sa.Column("popularity_count", sa.Integer(), server_default="0", nullable=False))
    op.add_column("opportunities", sa.Column("metadata_json", sa.JSON(), nullable=True))
    op.create_index(op.f("ix_opportunities_category_id"), "opportunities", ["category_id"], unique=False)
    op.create_index(op.f("ix_opportunities_student_source_id"), "opportunities", ["student_source_id"], unique=False)
    op.create_index(op.f("ix_opportunities_verification_status"), "opportunities", ["verification_status"], unique=False)
    op.create_index(op.f("ix_opportunities_work_mode"), "opportunities", ["work_mode"], unique=False)
    op.create_foreign_key("fk_opp_category_id", "opportunities", "opportunity_categories", ["category_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_opp_student_source_id", "opportunities", "opportunity_sources", ["student_source_id"], ["id"], ondelete="SET NULL")

    # 5. Opportunity Skills, Eligibility, Saved, Applications, Teams, Matches, AI, Resume
    op.create_table(
        "opportunity_skills",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("skill_name", sa.String(length=120), nullable=False),
        sa.Column("is_mandatory", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["opportunity_id"], ["opportunities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_opportunity_skills_opportunity_id"), "opportunity_skills", ["opportunity_id"], unique=False)
    op.create_index(op.f("ix_opportunity_skills_skill_name"), "opportunity_skills", ["skill_name"], unique=False)

    op.create_table(
        "opportunity_eligibility",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("eligible_degrees", sa.JSON(), nullable=False),
        sa.Column("eligible_branches", sa.JSON(), nullable=False),
        sa.Column("eligible_years", sa.JSON(), nullable=False),
        sa.Column("eligible_graduation_years", sa.JSON(), nullable=False),
        sa.Column("eligible_universities", sa.JSON(), nullable=False),
        sa.Column("eligible_colleges", sa.JSON(), nullable=False),
        sa.Column("min_cgpa", sa.Float(), nullable=True),
        sa.Column("max_active_backlogs", sa.Integer(), nullable=True),
        sa.Column("experience_required", sa.String(length=120), nullable=True),
        sa.Column("eligibility_notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["opportunity_id"], ["opportunities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("opportunity_id"),
    )
    op.create_index(op.f("ix_opportunity_eligibility_opportunity_id"), "opportunity_eligibility", ["opportunity_id"], unique=True)

    op.create_table(
        "saved_opportunities",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["opportunity_id"], ["opportunities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "opportunity_id", name="uq_saved_user_opp"),
    )
    op.create_index(op.f("ix_saved_opportunities_opportunity_id"), "saved_opportunities", ["opportunity_id"], unique=False)
    op.create_index(op.f("ix_saved_opportunities_user_id"), "saved_opportunities", ["user_id"], unique=False)

    op.create_table(
        "student_applications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("resume_document_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=320), nullable=False),
        sa.Column("organization_name", sa.String(length=240), nullable=False),
        sa.Column("application_url", sa.String(length=1000), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("follow_up_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("interview_details", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["opportunity_id"], ["opportunities.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resume_document_id"], ["student_documents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_student_applications_deadline_at"), "student_applications", ["deadline_at"], unique=False)
    op.create_index(op.f("ix_student_applications_opportunity_id"), "student_applications", ["opportunity_id"], unique=False)
    op.create_index(op.f("ix_student_applications_status"), "student_applications", ["status"], unique=False)
    op.create_index(op.f("ix_student_applications_user_id"), "student_applications", ["user_id"], unique=False)

    op.create_table(
        "application_status_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("application_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("from_status", sa.String(length=32), nullable=True),
        sa.Column("to_status", sa.String(length=32), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["application_id"], ["student_applications.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_application_status_history_application_id"), "application_status_history", ["application_id"], unique=False)

    op.create_table(
        "student_teams",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("leader_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("project_idea", sa.Text(), nullable=True),
        sa.Column("max_members", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["leader_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["opportunity_id"], ["opportunities.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_student_teams_leader_user_id"), "student_teams", ["leader_user_id"], unique=False)
    op.create_index(op.f("ix_student_teams_opportunity_id"), "student_teams", ["opportunity_id"], unique=False)

    op.create_table(
        "team_members",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("team_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(length=64), nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["team_id"], ["student_teams.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("team_id", "user_id", name="uq_team_user"),
    )
    op.create_index(op.f("ix_team_members_team_id"), "team_members", ["team_id"], unique=False)
    op.create_index(op.f("ix_team_members_user_id"), "team_members", ["user_id"], unique=False)

    op.create_table(
        "opportunity_matches",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("match_score", sa.Float(), nullable=False),
        sa.Column("eligibility_status", sa.String(length=32), nullable=False),
        sa.Column("satisfied_requirements", sa.JSON(), nullable=False),
        sa.Column("missing_skills", sa.JSON(), nullable=False),
        sa.Column("missing_documents", sa.JSON(), nullable=False),
        sa.Column("eligibility_concerns", sa.JSON(), nullable=False),
        sa.Column("recommended_steps", sa.JSON(), nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["opportunity_id"], ["opportunities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "opportunity_id", name="uq_match_user_opp"),
    )
    op.create_index(op.f("ix_opportunity_matches_opportunity_id"), "opportunity_matches", ["opportunity_id"], unique=False)
    op.create_index(op.f("ix_opportunity_matches_user_id"), "opportunity_matches", ["user_id"], unique=False)

    op.create_table(
        "resume_analyses",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("target_opportunity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("extracted_text", sa.Text(), nullable=False),
        sa.Column("extracted_skills", sa.JSON(), nullable=False),
        sa.Column("extracted_education", sa.JSON(), nullable=False),
        sa.Column("extracted_projects", sa.JSON(), nullable=False),
        sa.Column("extracted_experience", sa.JSON(), nullable=False),
        sa.Column("extracted_certifications", sa.JSON(), nullable=False),
        sa.Column("completeness_score", sa.Integer(), nullable=False),
        sa.Column("ats_feedback", sa.JSON(), nullable=False),
        sa.Column("missing_keywords", sa.JSON(), nullable=False),
        sa.Column("improvement_checklist", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["student_documents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["target_opportunity_id"], ["opportunities.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_resume_analyses_user_id"), "resume_analyses", ["user_id"], unique=False)

    op.create_table(
        "ai_conversations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("messages", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ai_conversations_user_id"), "ai_conversations", ["user_id"], unique=False)

    # 6. Generalize notifications for student-scoped alerts
    op.alter_column("notifications", "organization_id", existing_type=postgresql.UUID(as_uuid=True), nullable=True)
    op.add_column("notifications", sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("notifications", sa.Column("channel", sa.String(length=24), server_default="in_app", nullable=False))
    op.add_column("notifications", sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True))
    op.create_index(op.f("ix_notifications_opportunity_id"), "notifications", ["opportunity_id"], unique=False)
    op.create_foreign_key("fk_notif_opportunity_id", "notifications", "opportunities", ["opportunity_id"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    op.drop_constraint("fk_notif_opportunity_id", "notifications", type_="foreignkey")
    op.drop_index(op.f("ix_notifications_opportunity_id"), table_name="notifications")
    op.drop_column("notifications", "scheduled_for")
    op.drop_column("notifications", "channel")
    op.drop_column("notifications", "opportunity_id")
    op.alter_column("notifications", "organization_id", existing_type=postgresql.UUID(as_uuid=True), nullable=False)

    op.drop_index(op.f("ix_ai_conversations_user_id"), table_name="ai_conversations")
    op.drop_table("ai_conversations")
    op.drop_index(op.f("ix_resume_analyses_user_id"), table_name="resume_analyses")
    op.drop_table("resume_analyses")
    op.drop_index(op.f("ix_opportunity_matches_user_id"), table_name="opportunity_matches")
    op.drop_index(op.f("ix_opportunity_matches_opportunity_id"), table_name="opportunity_matches")
    op.drop_table("opportunity_matches")
    op.drop_index(op.f("ix_team_members_user_id"), table_name="team_members")
    op.drop_index(op.f("ix_team_members_team_id"), table_name="team_members")
    op.drop_table("team_members")
    op.drop_index(op.f("ix_student_teams_opportunity_id"), table_name="student_teams")
    op.drop_index(op.f("ix_student_teams_leader_user_id"), table_name="student_teams")
    op.drop_table("student_teams")
    op.drop_index(op.f("ix_application_status_history_application_id"), table_name="application_status_history")
    op.drop_table("application_status_history")
    op.drop_index(op.f("ix_student_applications_user_id"), table_name="student_applications")
    op.drop_index(op.f("ix_student_applications_status"), table_name="student_applications")
    op.drop_index(op.f("ix_student_applications_opportunity_id"), table_name="student_applications")
    op.drop_index(op.f("ix_student_applications_deadline_at"), table_name="student_applications")
    op.drop_table("student_applications")
    op.drop_index(op.f("ix_saved_opportunities_user_id"), table_name="saved_opportunities")
    op.drop_index(op.f("ix_saved_opportunities_opportunity_id"), table_name="saved_opportunities")
    op.drop_table("saved_opportunities")
    op.drop_index(op.f("ix_opportunity_eligibility_opportunity_id"), table_name="opportunity_eligibility")
    op.drop_table("opportunity_eligibility")
    op.drop_index(op.f("ix_opportunity_skills_skill_name"), table_name="opportunity_skills")
    op.drop_index(op.f("ix_opportunity_skills_opportunity_id"), table_name="opportunity_skills")
    op.drop_table("opportunity_skills")

    op.drop_constraint("fk_opp_student_source_id", "opportunities", type_="foreignkey")
    op.drop_constraint("fk_opp_category_id", "opportunities", type_="foreignkey")
    op.drop_index(op.f("ix_opportunities_work_mode"), table_name="opportunities")
    op.drop_index(op.f("ix_opportunities_verification_status"), table_name="opportunities")
    op.drop_index(op.f("ix_opportunities_student_source_id"), table_name="opportunities")
    op.drop_index(op.f("ix_opportunities_category_id"), table_name="opportunities")
    op.drop_column("opportunities", "metadata_json")
    op.drop_column("opportunities", "popularity_count")
    op.drop_column("opportunities", "is_open_to_all")
    op.drop_column("opportunities", "verification_status")
    op.drop_column("opportunities", "registration_fee_inr")
    op.drop_column("opportunities", "prize_amount_inr")
    op.drop_column("opportunities", "stipend_max_inr")
    op.drop_column("opportunities", "stipend_min_inr")
    op.drop_column("opportunities", "application_open_at")
    op.drop_column("opportunities", "official_apply_url")
    op.drop_column("opportunities", "work_mode")
    op.drop_column("opportunities", "category_id")
    op.drop_column("opportunities", "student_source_id")
    op.alter_column("opportunities", "source_id", existing_type=postgresql.UUID(as_uuid=True), nullable=False)
    op.alter_column("opportunities", "organization_id", existing_type=postgresql.UUID(as_uuid=True), nullable=False)

    op.drop_table("opportunity_sources")
    op.drop_index(op.f("ix_opportunity_categories_slug"), table_name="opportunity_categories")
    op.drop_table("opportunity_categories")
    op.drop_index(op.f("ix_student_documents_user_id"), table_name="student_documents")
    op.drop_index(op.f("ix_student_documents_doc_type"), table_name="student_documents")
    op.drop_table("student_documents")
    op.drop_index(op.f("ix_career_preferences_user_id"), table_name="career_preferences")
    op.drop_table("career_preferences")
    op.drop_index(op.f("ix_student_skills_user_id"), table_name="student_skills")
    op.drop_index(op.f("ix_student_skills_name"), table_name="student_skills")
    op.drop_table("student_skills")
    op.drop_index(op.f("ix_academic_profiles_user_id"), table_name="academic_profiles")
    op.drop_index(op.f("ix_academic_profiles_graduation_year"), table_name="academic_profiles")
    op.drop_index(op.f("ix_academic_profiles_degree"), table_name="academic_profiles")
    op.drop_index(op.f("ix_academic_profiles_current_year"), table_name="academic_profiles")
    op.drop_index(op.f("ix_academic_profiles_branch"), table_name="academic_profiles")
    op.drop_table("academic_profiles")
    op.drop_index(op.f("ix_student_profiles_user_id"), table_name="student_profiles")
    op.drop_table("student_profiles")
    op.drop_table("admin_users")
    op.drop_index(op.f("ix_users_role"), table_name="users")
    op.drop_column("users", "is_verified")
    op.drop_column("users", "role")
