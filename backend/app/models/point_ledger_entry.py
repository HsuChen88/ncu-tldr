import uuid
from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Identity, Index, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

POINT_REASON_CODES = ("review_base", "review_specific", "first_writer", "shop_purchase")
REVIEW_REASON_CODES = ("review_base", "review_specific", "first_writer")
POINT_REVOKE_SOURCES = ("system", "admin")


class PointLedgerEntry(Base):
    """Append-only points ledger. A balance is the sum of a user's ``amount``.

    A review grant has ``reverses_entry_id`` NULL and a positive amount. A revocation is a new row
    with the negated amount that points at the grant it cancels. A shop purchase is a negative row
    with ``reason_code = 'shop_purchase'`` and is never reversed. Rows are never updated.
    """

    __tablename__ = "point_ledger_entries"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=False), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    reason_code: Mapped[str] = mapped_column(Text, nullable=False)
    review_id: Mapped[int | None] = mapped_column(ForeignKey("reviews.id", ondelete="SET NULL"), nullable=True)
    review_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id", ondelete="SET NULL"), nullable=True)
    reverses_entry_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("point_ledger_entries.id"), nullable=True)
    revoke_source: Mapped[str | None] = mapped_column(Text, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "reason_code IN ('review_base', 'review_specific', 'first_writer', 'shop_purchase')",
            name="ck_point_ledger_entries_reason_code",
        ),
        CheckConstraint("amount <> 0", name="ck_point_ledger_entries_amount_nonzero"),
        CheckConstraint(
            "(reverses_entry_id IS NULL AND revoke_source IS NULL AND (amount > 0) = (reason_code <> 'shop_purchase'))"
            " OR (reverses_entry_id IS NOT NULL AND revoke_source IN ('system', 'admin') AND amount < 0"
            " AND reason_code <> 'shop_purchase')",
            name="ck_point_ledger_entries_grant_or_reversal",
        ),
        # A grant can be reversed at most once.
        Index("uq_point_ledger_entries_reverses", "reverses_entry_id", unique=True),
        Index("idx_point_ledger_entries_user_id", "user_id", "created_at"),
        Index("idx_point_ledger_entries_review_id", "review_id"),
        Index("idx_point_ledger_entries_course_reason", "course_id", "reason_code"),
    )
