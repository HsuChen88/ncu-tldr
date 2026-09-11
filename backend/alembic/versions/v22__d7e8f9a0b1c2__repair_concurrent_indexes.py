"""repair concurrent indexes created by historical migrations

Revision ID: d7e8f9a0b1c2
Revises: a9f4c2d1e8b7
Create Date: 2026-09-07

v5 and v20 originally used CREATE INDEX CONCURRENTLY without recovering the invalid
index that PostgreSQL can leave after an interrupted build. Updating those files helps
fresh installations, but databases already at head will never execute them again.
This forward repair gives those databases a real revision to apply and makes the
base-to-current CI upgrade observable rather than a no-op.
"""

from typing import Sequence, Union

from alembic import op

from app.db.index_ops import create_index_concurrently

revision: str = "d7e8f9a0b1c2"
down_revision: Union[str, Sequence[str], None] = "a9f4c2d1e8b7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_INDEXES = (
    (
        "idx_departments_college_id",
        'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_departments_college_id" ON "departments" ("college_id")',
    ),
    (
        "idx_cd_department_id",
        'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_cd_department_id" ON "course_departments" ("department_id")',
    ),
    (
        "idx_teacher_name",
        'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_teacher_name" ON "teachers" ("name")',
    ),
    (
        "idx_course_times_lookup",
        'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_course_times_lookup" ON "course_times" ("day", "period")',
    ),
    (
        "idx_courses_title_trgm",
        'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_courses_title_trgm" ON "courses" USING gin ("title" gin_trgm_ops)',
    ),
    (
        "idx_teachers_name_trgm",
        'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_teachers_name_trgm" ON "teachers" USING gin ("name" gin_trgm_ops)',
    ),
    (
        "idx_departments_name_trgm",
        'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_departments_name_trgm" ON "departments" USING gin ("name" gin_trgm_ops)',
    ),
    (
        "idx_colleges_name_trgm",
        'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_colleges_name_trgm" ON "colleges" USING gin ("name" gin_trgm_ops)',
    ),
    (
        "idx_courses_class_no_trgm",
        'CREATE INDEX CONCURRENTLY IF NOT EXISTS "idx_courses_class_no_trgm" ON "courses" USING gin ("class_no" gin_trgm_ops)',
    ),
)


def upgrade() -> None:
    """Rebuild only missing or invalid concurrent indexes."""
    with op.get_context().autocommit_block():
        bind = op.get_bind()
        for name, ddl in _INDEXES:
            create_index_concurrently(bind, name, ddl)


def downgrade() -> None:
    """Keep indexes owned by v5/v20; this revision only repairs their state."""
    pass
