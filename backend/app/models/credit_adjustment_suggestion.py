import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Identity, Index, Integer, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

CREDIT_SUGGESTION_STATUSES = ("suggested", "confirmed", "rejected", "revoked")


class CreditAdjustmentSuggestion(Base):
    """A proposed account-credit penalty. Only a human confirmation makes it effective."""

    __tablename__ = "credit_adjustment_suggestions"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=False), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    review_id: Mapped[int] = mapped_column(ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False)
    review_version: Mapped[int] = mapped_column(Integer, nullable=False)
    job_id: Mapped[int | None] = mapped_column(ForeignKey("review_moderation_jobs.id", ondelete="SET NULL"), nullable=True)
    reason_codes: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=sa.text("'suggested'"), default="suggested")
    decided_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    revoked_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoke_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "status IN ('suggested', 'confirmed', 'rejected', 'revoked')",
            name="ck_credit_adjustment_suggestions_status",
        ),
        # One review can never carry two live suggestions, hence never two penalties.
        Index(
            "uq_credit_suggestions_review_active",
            "review_id",
            unique=True,
            postgresql_where=sa.text("status IN ('suggested', 'confirmed')"),
        ),
        Index("idx_credit_suggestions_user_id", "user_id"),
    )
