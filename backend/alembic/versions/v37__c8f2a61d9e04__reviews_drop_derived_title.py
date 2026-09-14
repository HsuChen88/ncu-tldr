"""Drop review title after the application no longer reads or writes it."""

import sqlalchemy as sa
from alembic import op

revision = "c8f2a61d9e04"
down_revision = "b2d7c4e9f1a0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("reviews", "title")


def downgrade() -> None:
    # Historical custom titles cannot be reconstructed.
    op.add_column("reviews", sa.Column("title", sa.Text(), nullable=False, server_default=""))
    op.execute("""
        UPDATE reviews AS review
        SET title = '[' || review.semester || '] ' || course.title
        FROM courses AS course
        WHERE course.id = review.course_id
    """)
