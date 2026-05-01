"""add trigram indexes for search

Revision ID: f1a2b3c4d5e6
Revises: b5c6d7e8f9a0
Create Date: 2026-05-01

"""

from typing import Sequence, Union

from alembic import op

revision: str = "f1a2b3c4d5e6"
down_revision: Union[str, Sequence[str], None] = "b5c6d7e8f9a0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    with op.get_context().autocommit_block():
        op.create_index(
            "idx_courses_title_trgm",
            "courses",
            ["title"],
            postgresql_using="gin",
            postgresql_ops={"title": "gin_trgm_ops"},
            postgresql_concurrently=True,
        )
        op.create_index(
            "idx_teachers_name_trgm",
            "teachers",
            ["name"],
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
            postgresql_concurrently=True,
        )
        op.create_index(
            "idx_departments_name_trgm",
            "departments",
            ["name"],
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
            postgresql_concurrently=True,
        )
        op.create_index(
            "idx_colleges_name_trgm",
            "colleges",
            ["name"],
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
            postgresql_concurrently=True,
        )
        op.create_index(
            "idx_courses_class_no_trgm",
            "courses",
            ["class_no"],
            postgresql_using="gin",
            postgresql_ops={"class_no": "gin_trgm_ops"},
            postgresql_concurrently=True,
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.get_context().autocommit_block():
        op.drop_index("idx_courses_class_no_trgm", table_name="courses", postgresql_concurrently=True)
        op.drop_index("idx_colleges_name_trgm", table_name="colleges", postgresql_concurrently=True)
        op.drop_index("idx_departments_name_trgm", table_name="departments", postgresql_concurrently=True)
        op.drop_index("idx_teachers_name_trgm", table_name="teachers", postgresql_concurrently=True)
        op.drop_index("idx_courses_title_trgm", table_name="courses", postgresql_concurrently=True)
