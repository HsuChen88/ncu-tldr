"""Store course snapshots and record host-scheduled sync runs.

Revision ID: 21d7776d2812
Revises: d3a8f15b7c92
Create Date: 2027-01-01

Note:
    ADR 0003. Course sync moves from the HTTP push endpoint to a one-shot CLI run by a
    host timer, so a run no longer has an arq job id, and a failure can happen before
    the snapshot exists at all (the fetch stage).

    Expand only: the previous application SHA still writes job_id and the four old
    statuses, both of which remain valid. No data backfill: new columns carry defaults.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "21d7776d2812"
down_revision: str | Sequence[str] | None = "d3a8f15b7c92"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OLD_STATUSES = "'running', 'succeeded', 'failed', 'rejected'"
_NEW_STATUSES = "'running', 'succeeded', 'unchanged', 'failed', 'rejected'"


def upgrade() -> None:
    op.create_table(
        "course_sync_snapshots",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("content_sha256", sa.Text(), nullable=False),
        sa.Column("semester", sa.Text(), nullable=True),
        sa.Column("source_version", sa.Text(), nullable=True),
        sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("uq_course_sync_snapshots_content_sha256", "course_sync_snapshots", ["content_sha256"], unique=True)

    # Dropping NOT NULL is a catalog-only change; the unique index still admits many NULLs.
    op.alter_column("course_sync_runs", "job_id", existing_type=sa.Text(), nullable=True)
    op.add_column("course_sync_runs", sa.Column("snapshot_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_course_sync_runs_snapshot_id",
        "course_sync_runs",
        "course_sync_snapshots",
        ["snapshot_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index("idx_course_sync_runs_snapshot_id", "course_sync_runs", ["snapshot_id"])
    # Constant defaults: added without a table rewrite. Rows from the HTTP era were imports.
    op.add_column("course_sync_runs", sa.Column("stage", sa.Text(), server_default=sa.text("'import'"), nullable=False))
    op.add_column("course_sync_runs", sa.Column("trigger", sa.Text(), server_default=sa.text("'manual'"), nullable=False))
    op.add_column("course_sync_runs", sa.Column("notified_at", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint("ck_course_sync_runs_stage", "course_sync_runs", "stage IN ('fetch', 'import')")
    op.create_check_constraint("ck_course_sync_runs_trigger", "course_sync_runs", "trigger IN ('scheduled', 'manual')")
    op.drop_constraint("ck_course_sync_runs_status", "course_sync_runs", type_="check")
    op.create_check_constraint("ck_course_sync_runs_status", "course_sync_runs", f"status IN ({_NEW_STATUSES})")


def downgrade() -> None:
    # Fold the new rows into shapes the old schema accepts rather than deleting history.
    op.execute("UPDATE course_sync_runs SET status = 'succeeded' WHERE status = 'unchanged'")
    op.execute("UPDATE course_sync_runs SET job_id = 'cli-' || id WHERE job_id IS NULL")
    op.drop_constraint("ck_course_sync_runs_status", "course_sync_runs", type_="check")
    op.create_check_constraint("ck_course_sync_runs_status", "course_sync_runs", f"status IN ({_OLD_STATUSES})")
    op.drop_constraint("ck_course_sync_runs_trigger", "course_sync_runs", type_="check")
    op.drop_constraint("ck_course_sync_runs_stage", "course_sync_runs", type_="check")
    op.drop_column("course_sync_runs", "notified_at")
    op.drop_column("course_sync_runs", "trigger")
    op.drop_column("course_sync_runs", "stage")
    op.drop_index("idx_course_sync_runs_snapshot_id", table_name="course_sync_runs")
    op.drop_constraint("fk_course_sync_runs_snapshot_id", "course_sync_runs", type_="foreignkey")
    op.drop_column("course_sync_runs", "snapshot_id")
    op.alter_column("course_sync_runs", "job_id", existing_type=sa.Text(), nullable=False)
    op.drop_index("uq_course_sync_snapshots_content_sha256", table_name="course_sync_snapshots")
    op.drop_table("course_sync_snapshots")
