"""Add points-shop purchases and allow purchase debits in the points ledger."""

import sqlalchemy as sa

from alembic import op

revision = "f3a7d2c9b8e1"
down_revision = "e6c1b9a4f2d7"
branch_labels = None
depends_on = None

_OLD_REASONS = "reason_code IN ('review_base', 'review_specific', 'first_writer')"
_NEW_REASONS = "reason_code IN ('review_base', 'review_specific', 'first_writer', 'shop_purchase')"
_OLD_SHAPE = (
    "(reverses_entry_id IS NULL AND revoke_source IS NULL AND amount > 0)"
    " OR (reverses_entry_id IS NOT NULL AND revoke_source IN ('system', 'admin') AND amount < 0)"
)
_NEW_SHAPE = (
    "(reverses_entry_id IS NULL AND revoke_source IS NULL AND (amount > 0) = (reason_code <> 'shop_purchase'))"
    " OR (reverses_entry_id IS NOT NULL AND revoke_source IN ('system', 'admin') AND amount < 0"
    " AND reason_code <> 'shop_purchase')"
)


def _replace_checks(reasons: str, shape: str) -> None:
    # The ledger is small and new; re-validating its rows is cheap.
    op.drop_constraint("ck_point_ledger_entries_reason_code", "point_ledger_entries", type_="check")
    op.drop_constraint("ck_point_ledger_entries_grant_or_reversal", "point_ledger_entries", type_="check")
    op.create_check_constraint("ck_point_ledger_entries_reason_code", "point_ledger_entries", reasons)
    op.create_check_constraint("ck_point_ledger_entries_grant_or_reversal", "point_ledger_entries", shape)


def upgrade() -> None:
    _replace_checks(_NEW_REASONS, _NEW_SHAPE)
    op.create_table(
        "shop_purchases",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", sa.Text(), nullable=False),
        sa.Column("product_name", sa.Text(), nullable=False),
        sa.Column("price", sa.Integer(), nullable=False),
        sa.Column("ledger_entry_id", sa.BigInteger(), sa.ForeignKey("point_ledger_entries.id"), nullable=False),
        sa.Column("request_id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("price > 0", name="ck_shop_purchases_price_positive"),
        sa.UniqueConstraint("ledger_entry_id", name="uq_shop_purchases_ledger_entry_id"),
        sa.UniqueConstraint("user_id", "request_id", name="uq_shop_purchases_user_request"),
    )
    op.create_index("idx_shop_purchases_user_created", "shop_purchases", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_table("shop_purchases")
    op.execute("DELETE FROM point_ledger_entries WHERE reason_code = 'shop_purchase'")
    _replace_checks(_OLD_REASONS, _OLD_SHAPE)
