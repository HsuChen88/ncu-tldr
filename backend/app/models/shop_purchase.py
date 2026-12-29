import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Identity, Index, Integer, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ShopPurchase(Base):
    """One points-shop purchase. The points are spent by ``ledger_entry_id`` in the points ledger."""

    __tablename__ = "shop_purchases"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=False), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    #: Catalog id, e.g. ``lottery_ticket``; name and price are snapshots taken at purchase time.
    product_id: Mapped[str] = mapped_column(Text, nullable=False)
    product_name: Mapped[str] = mapped_column(Text, nullable=False)
    price: Mapped[int] = mapped_column(Integer, nullable=False)
    ledger_entry_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("point_ledger_entries.id"), nullable=False)
    #: Client-generated id so a retried or double-clicked purchase is charged once.
    request_id: Mapped[uuid.UUID] = mapped_column(sa.UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint("price > 0", name="ck_shop_purchases_price_positive"),
        UniqueConstraint("ledger_entry_id", name="uq_shop_purchases_ledger_entry_id"),
        UniqueConstraint("user_id", "request_id", name="uq_shop_purchases_user_request"),
        Index("idx_shop_purchases_user_created", "user_id", "created_at"),
    )
