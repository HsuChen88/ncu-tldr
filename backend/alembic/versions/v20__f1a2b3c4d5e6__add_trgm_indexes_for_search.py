"""add trigram indexes for search

Revision ID: f1a2b3c4d5e6
Revises: b5c6d7e8f9a0
Create Date: 2026-05-01

Note:
    CREATE INDEX CONCURRENTLY 無法在交易中執行，因此必須包在 autocommit_block 內。
    非交易式的副作用是：中途失敗會殘留 invalid index，而 alembic_version 不會前進。
    IF NOT EXISTS 本身不足以修復——它會把 invalid index 當成「已存在」而靜默跳過，
    讓 migration 前進卻留下永遠用不到的索引。因此建立前先查 pg_index.indisvalid，
    只移除已確認 invalid 的同名索引，建立後再確認新索引為 valid。原則見 AGENTS.md。
"""

from typing import Sequence, Union

from alembic import op

from app.db.index_ops import create_index_concurrently

revision: str = "f1a2b3c4d5e6"
down_revision: Union[str, Sequence[str], None] = "b5c6d7e8f9a0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # CREATE EXTENSION IF NOT EXISTS 本身即為冪等
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    with op.get_context().autocommit_block():
        create_index_concurrently(
            op.get_bind(),
            "idx_courses_title_trgm",
            'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_courses_title_trgm" '
            'ON "courses" USING gin ("title" gin_trgm_ops)',
        )
        create_index_concurrently(
            op.get_bind(),
            "idx_teachers_name_trgm",
            'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_teachers_name_trgm" '
            'ON "teachers" USING gin ("name" gin_trgm_ops)',
        )
        create_index_concurrently(
            op.get_bind(),
            "idx_departments_name_trgm",
            'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_departments_name_trgm" '
            'ON "departments" USING gin ("name" gin_trgm_ops)',
        )
        create_index_concurrently(
            op.get_bind(),
            "idx_colleges_name_trgm",
            'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_colleges_name_trgm" '
            'ON "colleges" USING gin ("name" gin_trgm_ops)',
        )
        create_index_concurrently(
            op.get_bind(),
            "idx_courses_class_no_trgm",
            'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_courses_class_no_trgm" '
            'ON "courses" USING gin ("class_no" gin_trgm_ops)',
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
