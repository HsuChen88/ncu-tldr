import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Identity, Index, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

CREDIT_REASON_CODES = ("penalty", "admin_adjustment")


class CreditLedgerEntry(Base):
    """Append-only account credit ledger. The current score is the newest row's ``score_after``.

    Each change is applied in order and clamped to the score range, so ``applied_delta`` can be
    smaller than ``requested_delta``. A reversal is a new row with the same ``reason_code`` that
    points at the row it cancels and requests the negated ``applied_delta``. Rows are never updated.
    """

    __tablename__ = "credit_ledger_entries"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=False), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    reason_code: Mapped[str] = mapped_column(Text, nullable=False)
    requested_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    applied_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    score_after: Mapped[int] = mapped_column(Integer, nullable=False)
    suggestion_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("credit_adjustment_suggestions.id", ondelete="SET NULL"), nullable=True
    )
    reverses_entry_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("credit_ledger_entries.id"), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint("reason_code IN ('penalty', 'admin_adjustment')", name="ck_credit_ledger_entries_reason_code"),
        CheckConstraint("score_after >= 0", name="ck_credit_ledger_entries_score_nonnegative"),
        CheckConstraint("reverses_entry_id IS NOT NULL OR requested_delta <> 0", name="ck_credit_ledger_entries_requested_nonzero"),
        # Manual adjustments and every reversal must say why.
        CheckConstraint(
            "(reason_code <> 'admin_adjustment' AND reverses_entry_id IS NULL) OR note IS NOT NULL",
            name="ck_credit_ledger_entries_note_required",
        ),
        # An entry can be reversed at most once.
        Index("uq_credit_ledger_entries_reverses", "reverses_entry_id", unique=True),
        # A confirmed suggestion deducts at most once.
        Index(
            "uq_credit_ledger_entries_suggestion_penalty",
            "suggestion_id",
            unique=True,
            postgresql_where=sa.text("reverses_entry_id IS NULL"),
        ),
        Index("idx_credit_ledger_entries_user_id", "user_id", "id"),
    )
