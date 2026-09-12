import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.user import User


class PostComment(Base):
    __tablename__ = "post_comments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    post_id: Mapped[int] = mapped_column(ForeignKey("posts.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("post_comments.id", ondelete="SET NULL"))
    content: Mapped[str] = mapped_column(Text, nullable=False)
    likes: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sa.text("0"))
    dislikes: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sa.text("0"))
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sa.false())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user: Mapped[User | None] = relationship(lazy="selectin")

    __table_args__ = (
        CheckConstraint("length(trim(content)) BETWEEN 1 AND 2000", name="ck_post_comments_content"),
        CheckConstraint("likes >= 0 AND dislikes >= 0", name="ck_post_comments_votes"),
        Index("idx_post_comments_post_created", "post_id", "created_at", "id"),
        Index("idx_post_comments_parent_id", "parent_id"),
        Index("idx_post_comments_user_id", "user_id"),
    )
