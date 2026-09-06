"""add trigram indexes for search

Revision ID: f1a2b3c4d5e6
Revises: b5c6d7e8f9a0
Create Date: 2026-05-01

Note:
    與 v5 相同，CREATE INDEX CONCURRENTLY 必須在 autocommit_block 內執行，
    中途失敗會殘留 invalid index 且 alembic_version 不會前進。
    因此全部改用 IF NOT EXISTS / IF EXISTS，使本 migration 可重跑。
    重跑前須查 pg_index.indisvalid，且只移除已確認為 invalid 的索引；原則見 AGENTS.md。
"""

from typing import Sequence, Union

from alembic import op

revision: str = "f1a2b3c4d5e6"
down_revision: Union[str, Sequence[str], None] = "b5c6d7e8f9a0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # CREATE EXTENSION IF NOT EXISTS 本身即為冪等
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    with op.get_context().autocommit_block():
        op.execute(
            'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_courses_title_trgm" '
            'ON "courses" USING gin ("title" gin_trgm_ops)'
        )
        op.execute(
            'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_teachers_name_trgm" '
            'ON "teachers" USING gin ("name" gin_trgm_ops)'
        )
        op.execute(
            'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_departments_name_trgm" '
            'ON "departments" USING gin ("name" gin_trgm_ops)'
        )
        op.execute(
            'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_colleges_name_trgm" '
            'ON "colleges" USING gin ("name" gin_trgm_ops)'
        )
        op.execute(
            'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_courses_class_no_trgm" '
            'ON "courses" USING gin ("class_no" gin_trgm_ops)'
        )


def downgrade() -> None:
    """Downgrade schema.

    僅供本機開發使用；正式環境採 forward-fix only 政策，不執行 downgrade。
    """
    with op.get_context().autocommit_block():
        op.execute('DROP INDEX CONCURRENTLY IF EXISTS "idx_courses_class_no_trgm"')
        op.execute('DROP INDEX CONCURRENTLY IF EXISTS "idx_colleges_name_trgm"')
        op.execute('DROP INDEX CONCURRENTLY IF EXISTS "idx_departments_name_trgm"')
        op.execute('DROP INDEX CONCURRENTLY IF EXISTS "idx_teachers_name_trgm"')
        op.execute('DROP INDEX CONCURRENTLY IF EXISTS "idx_courses_title_trgm"')
