import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, SmallInteger
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PostCommentReaction(Base):
    __tablename__ = "post_comment_reactions"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    comment_id: Mapped[int] = mapped_column(ForeignKey("post_comments.id", ondelete="CASCADE"), primary_key=True)
    reaction: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    __table_args__ = (
        CheckConstraint("reaction IN (-1, 1)", name="ck_post_comment_reactions_value"),
        Index("idx_post_comment_reactions_comment_id", "comment_id"),
    )
