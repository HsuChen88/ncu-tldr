"""add course_sync_runs

Revision ID: e5b82c4f9a17
Revises: a6f39d5c81b4
Create Date: 2026-09-12

Note:
    ADR 0002 §3.7.2。排程同步過去不留任何持久痕跡：task 只回傳 sql_count 給 arq
    result（keep_result 一小時後過期），metadata 存的是 all.json 自帶的版本而非
    同步結果，因此排程失敗時無人會察覺。

    本表獨立於課程結構，沒有資料需要回填。
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "e5b82c4f9a17"
down_revision: Union[str, Sequence[str], None] = "a6f39d5c81b4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create the sync run log."""
    op.create_table(
        "course_sync_runs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("job_id", sa.Text(), nullable=False),
        sa.Column("semester", sa.Text(), nullable=True),
        sa.Column("source_version", sa.Text(), nullable=True),
        sa.Column("source_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column(
            "affected",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('running', 'succeeded', 'failed', 'rejected')",
            name="ck_course_sync_runs_status",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("uq_course_sync_runs_job_id", "course_sync_runs", ["job_id"], unique=True)
    op.execute('CREATE INDEX "idx_course_sync_runs_started_at" ON "course_sync_runs" ("started_at" DESC)')


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("idx_course_sync_runs_started_at", table_name="course_sync_runs")
    op.drop_index("uq_course_sync_runs_job_id", table_name="course_sync_runs")
    op.drop_table("course_sync_runs")
