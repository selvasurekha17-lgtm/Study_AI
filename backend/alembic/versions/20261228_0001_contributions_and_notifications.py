"""Add student question_paper_submissions and notifications tables (additive only).

Revision ID: 20261228_0001
Revises: 
Create Date: 2026-12-28
"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "20261228_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "question_paper_submissions" not in existing_tables:
        op.create_table(
            "question_paper_submissions",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column(
                "student_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "subject_id",
                sa.Integer(),
                sa.ForeignKey("subjects.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("subject_name", sa.String(length=80), nullable=False),
            sa.Column("academic_year", sa.Integer(), nullable=False),
            sa.Column("class_level", sa.Integer(), nullable=False, server_default="12"),
            sa.Column(
                "exam_type",
                sa.String(length=60),
                nullable=False,
                server_default="CBSE Board Examination",
            ),
            sa.Column("title", sa.String(length=220), nullable=False),
            sa.Column("description", sa.Text(), nullable=False, server_default=""),
            sa.Column("original_filename", sa.String(length=255), nullable=False),
            sa.Column("stored_filename", sa.String(length=255), nullable=False),
            sa.Column("file_path", sa.String(length=500), nullable=False),
            sa.Column("file_size_bytes", sa.Integer(), nullable=False),
            sa.Column("file_hash", sa.String(length=64), nullable=False),
            sa.Column("extracted_text", sa.Text(), nullable=True),
            sa.Column("detected_subject", sa.String(length=80), nullable=True),
            sa.Column("detected_class", sa.String(length=40), nullable=True),
            sa.Column(
                "validation_status",
                sa.String(length=40),
                nullable=False,
                server_default="valid",
            ),
            sa.Column("validation_confidence", sa.Float(), nullable=False, server_default="0"),
            sa.Column("validation_message", sa.Text(), nullable=False, server_default=""),
            sa.Column(
                "submission_status",
                sa.String(length=30),
                nullable=False,
                server_default="pending_review",
            ),
            sa.Column(
                "approved_paper_id",
                sa.Integer(),
                sa.ForeignKey("question_papers.id", ondelete="SET NULL"),
                nullable=True,
                unique=True,
            ),
            sa.Column(
                "reviewed_by_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("rejection_reason", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_qp_sub_id", "question_paper_submissions", ["id"])
        op.create_index("ix_qp_sub_student_id", "question_paper_submissions", ["student_id"])
        op.create_index("ix_qp_sub_subject_id", "question_paper_submissions", ["subject_id"])
        op.create_index("ix_qp_sub_subject_name", "question_paper_submissions", ["subject_name"])
        op.create_index("ix_qp_sub_academic_year", "question_paper_submissions", ["academic_year"])
        op.create_index("ix_qp_sub_file_hash", "question_paper_submissions", ["file_hash"])
        op.create_index("ix_qp_sub_validation_status", "question_paper_submissions", ["validation_status"])
        op.create_index("ix_qp_sub_submission_status", "question_paper_submissions", ["submission_status"])
        op.create_index(
            "ix_qp_sub_status_created",
            "question_paper_submissions",
            ["submission_status", "created_at"],
        )

    if "notifications" not in existing_tables:
        op.create_table(
            "notifications",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column(
                "recipient_id",
                sa.Integer(),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("notification_type", sa.String(length=60), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("entity_type", sa.String(length=60), nullable=True),
            sa.Column("entity_id", sa.Integer(), nullable=True),
            sa.Column("is_read", sa.Boolean(), nullable=False, server_default="0"),
            sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_notifications_id", "notifications", ["id"])
        op.create_index("ix_notifications_recipient_id", "notifications", ["recipient_id"])
        op.create_index("ix_notifications_type", "notifications", ["notification_type"])
        op.create_index("ix_notifications_is_read", "notifications", ["is_read"])
        op.create_index("ix_notifications_created_at", "notifications", ["created_at"])
        op.create_index(
            "ix_notif_recipient_unread",
            "notifications",
            ["recipient_id", "is_read", "created_at"],
        )


def downgrade() -> None:
    op.drop_table("notifications")
    op.drop_table("question_paper_submissions")
