"""Add article comments and reactions."""

import sqlalchemy as sa

from alembic import op

revision = "f4b7a2d53c10"
down_revision = "c7d2f91a6b03"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "post_comments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("post_id", sa.Integer(), sa.ForeignKey("posts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("parent_id", sa.Integer(), sa.ForeignKey("post_comments.id", ondelete="SET NULL")),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("likes", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("dislikes", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("length(trim(content)) BETWEEN 1 AND 2000", name="ck_post_comments_content"),
        sa.CheckConstraint("likes >= 0 AND dislikes >= 0", name="ck_post_comments_votes"),
    )
    op.create_index("idx_post_comments_post_created", "post_comments", ["post_id", "created_at", "id"])
    op.create_index("idx_post_comments_parent_id", "post_comments", ["parent_id"])
    op.create_index("idx_post_comments_user_id", "post_comments", ["user_id"])

    op.create_table(
        "post_comment_reactions",
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("comment_id", sa.Integer(), sa.ForeignKey("post_comments.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("reaction", sa.SmallInteger(), nullable=False),
        sa.CheckConstraint("reaction IN (-1, 1)", name="ck_post_comment_reactions_value"),
    )
    op.create_index("idx_post_comment_reactions_comment_id", "post_comment_reactions", ["comment_id"])


def downgrade() -> None:
    op.drop_table("post_comment_reactions")
    op.drop_table("post_comments")
