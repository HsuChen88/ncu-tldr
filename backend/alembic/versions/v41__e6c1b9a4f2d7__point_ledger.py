"""Add the append-only review points ledger."""

import sqlalchemy as sa

from alembic import op

revision = "e6c1b9a4f2d7"
down_revision = "21d7776d2812"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # New empty table: no locks on existing data. Points for existing reviews are granted by
    # ``python -m app.cli.backfill_review_points`` after deployment.
    op.create_table(
        "point_ledger_entries",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("reason_code", sa.Text(), nullable=False),
        sa.Column("review_id", sa.Integer(), sa.ForeignKey("reviews.id", ondelete="SET NULL"), nullable=True),
        sa.Column("review_version", sa.Integer(), nullable=True),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="SET NULL"), nullable=True),
        sa.Column(
            "reverses_entry_id",
            sa.BigInteger(),
            sa.ForeignKey("point_ledger_entries.id"),
            nullable=True,
        ),
        sa.Column("revoke_source", sa.Text(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "reason_code IN ('review_base', 'review_specific', 'first_writer')",
            name="ck_point_ledger_entries_reason_code",
        ),
        sa.CheckConstraint("amount <> 0", name="ck_point_ledger_entries_amount_nonzero"),
        sa.CheckConstraint(
            "(reverses_entry_id IS NULL AND revoke_source IS NULL AND amount > 0)"
            " OR (reverses_entry_id IS NOT NULL AND revoke_source IN ('system', 'admin') AND amount < 0)",
            name="ck_point_ledger_entries_grant_or_reversal",
        ),
    )
    op.create_index("uq_point_ledger_entries_reverses", "point_ledger_entries", ["reverses_entry_id"], unique=True)
    op.create_index("idx_point_ledger_entries_user_id", "point_ledger_entries", ["user_id", "created_at"])
    op.create_index("idx_point_ledger_entries_review_id", "point_ledger_entries", ["review_id"])
    op.create_index("idx_point_ledger_entries_course_reason", "point_ledger_entries", ["course_id", "reason_code"])


def downgrade() -> None:
    op.drop_table("point_ledger_entries")
