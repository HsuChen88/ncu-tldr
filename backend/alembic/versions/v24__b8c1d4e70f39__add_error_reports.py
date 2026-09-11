"""add error_reports

Revision ID: b8c1d4e70f39
Revises: e3a7c9b15d24
Create Date: 2026-09-12

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b8c1d4e70f39"
down_revision: Union[str, Sequence[str], None] = "e3a7c9b15d24"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "error_reports",
        sa.Column(
            "id",
            sa.UUID(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("error_id", sa.String(length=36), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="new", nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("stack", sa.Text(), nullable=True),
        sa.Column("user_description", sa.Text(), nullable=True),
        sa.Column("route", sa.Text(), nullable=True),
        sa.Column("api_path", sa.Text(), nullable=True),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("app_version", sa.String(length=32), nullable=True),
        sa.Column("admin_note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("source IN ('user', 'server')", name="ck_error_reports_source"),
        sa.CheckConstraint(
            "status IN ('new', 'investigating', 'resolved', 'ignored')",
            name="ck_error_reports_status",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_error_reports_created_at",
        "error_reports",
        [sa.text("created_at DESC")],
        unique=False,
    )
    op.create_index("idx_error_reports_status", "error_reports", ["status"], unique=False)
    op.create_index("idx_error_reports_error_id", "error_reports", ["error_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("idx_error_reports_error_id", table_name="error_reports")
    op.drop_index("idx_error_reports_status", table_name="error_reports")
    op.drop_index("idx_error_reports_created_at", table_name="error_reports")
    op.drop_table("error_reports")
