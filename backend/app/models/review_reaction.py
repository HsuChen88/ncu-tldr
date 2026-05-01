import uuid

from sqlalchemy import ForeignKey, Index, SmallInteger
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ReviewReaction(Base):
    __tablename__ = "review_reactions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    review_id: Mapped[int] = mapped_column(
        ForeignKey("reviews.id", ondelete="CASCADE"), primary_key=True
    )
    reaction: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    __table_args__ = (Index("idx_review_reactions_review_id", "review_id"),)
