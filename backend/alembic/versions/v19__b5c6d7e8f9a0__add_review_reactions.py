"""add review reactions

Revision ID: b5c6d7e8f9a0
Revises: c4d5e6f7a1b2
Create Date: 2026-04-30

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b5c6d7e8f9a0"
down_revision: Union[str, Sequence[str], None] = "c4d5e6f7a1b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "review_reactions",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("review_id", sa.Integer(), nullable=False),
        sa.Column(
            "reaction",
            sa.Enum("like", "dislike", name="reaction_type", create_type=False),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["review_id"], ["reviews.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "review_id"),
    )
    op.create_index(
        "idx_review_reactions_review_id",
        "review_reactions",
        ["review_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("idx_review_reactions_review_id", table_name="review_reactions")
    op.drop_table("review_reactions")
