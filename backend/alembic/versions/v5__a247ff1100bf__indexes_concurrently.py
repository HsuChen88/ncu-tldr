"""migration 5 indexes concurrently

Revision ID: a247ff1100bf
Revises: e2f220a299e5
Create Date: 2026-03-17 23:48:14.780685

Note:
    CREATE INDEX CONCURRENTLY 無法在交易中執行，因此必須包在 autocommit_block 內。
    非交易式的副作用是：中途失敗會殘留 invalid index，而 alembic_version 不會前進，
    重跑會撞名。故一律使用 IF NOT EXISTS / IF EXISTS 讓本 migration 可重跑。
    重跑前須查 pg_index.indisvalid，且只移除已確認為 invalid 的索引；原則見 AGENTS.md。
"""

from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "a247ff1100bf"
down_revision: Union[str, Sequence[str], None] = "e2f220a299e5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.get_context().autocommit_block():
        op.execute(
            'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_departments_college_id" '
            'ON "departments" ("college_id")'
        )
        op.execute(
            'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_cd_department_id" '
            'ON "course_departments" ("department_id")'
        )
        op.execute(
            'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_teacher_name" '
            'ON "teachers" ("name")'
        )
        op.execute(
            'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_course_times_lookup" '
            'ON "course_times" ("day", "period")'
        )


def downgrade() -> None:
    """Downgrade schema.

    僅供本機開發使用；正式環境採 forward-fix only 政策，不執行 downgrade。
    """
    with op.get_context().autocommit_block():
        op.execute('DROP INDEX CONCURRENTLY IF EXISTS "idx_course_times_lookup"')
        op.execute('DROP INDEX CONCURRENTLY IF EXISTS "idx_teacher_name"')
        op.execute('DROP INDEX CONCURRENTLY IF EXISTS "idx_cd_department_id"')
        op.execute('DROP INDEX CONCURRENTLY IF EXISTS "idx_departments_college_id"')
