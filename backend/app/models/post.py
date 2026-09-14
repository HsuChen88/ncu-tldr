import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.user import User


class Post(Base):
    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    board: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    user: Mapped[User | None] = relationship(lazy="selectin")

    __table_args__ = (
        CheckConstraint("board IN ('課業討論', '考古專區', '心情抒發', '瞎聊', '求職', '留學')", name="ck_posts_board"),
        CheckConstraint("length(trim(title)) BETWEEN 1 AND 120", name="ck_posts_title"),
        CheckConstraint("length(trim(content)) BETWEEN 1 AND 10000", name="ck_posts_content"),
        Index("idx_posts_created_id", "created_at", "id"),
        Index("idx_posts_board_created_id", "board", "created_at", "id"),
    )
