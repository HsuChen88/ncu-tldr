import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.post_comment import PostComment
from app.models.post_comment_reaction import PostCommentReaction


class PostCommentRepository:
    async def list_by_post(self, db: AsyncSession, post_id: int) -> list[PostComment]:
        result = await db.scalars(
            select(PostComment)
            .where(PostComment.post_id == post_id)
            .options(selectinload(PostComment.user))
            .order_by(PostComment.created_at, PostComment.id)
        )
        return list(result.all())

    async def get_active(self, db: AsyncSession, post_id: int, comment_id: int, *, lock: bool = False) -> PostComment | None:
        query = select(PostComment).where(
            PostComment.post_id == post_id,
            PostComment.id == comment_id,
            PostComment.is_deleted.is_(False),
        )
        if lock:
            query = query.with_for_update()
        return (await db.scalars(query)).one_or_none()

    async def create(self, db: AsyncSession, post_id: int, user_id: uuid.UUID, content: str, parent_id: int | None) -> PostComment:
        comment = PostComment(post_id=post_id, user_id=user_id, parent_id=parent_id, content=content)
        db.add(comment)
        await db.flush()
        await db.refresh(comment, attribute_names=["user"])
        return comment

    async def reactions_for_user(self, db: AsyncSession, user_id: uuid.UUID, comment_ids: list[int]) -> dict[int, int]:
        if not comment_ids:
            return {}
        result = await db.scalars(
            select(PostCommentReaction).where(
                PostCommentReaction.user_id == user_id,
                PostCommentReaction.comment_id.in_(comment_ids),
            )
        )
        return {reaction.comment_id: reaction.reaction for reaction in result}

    async def react(
        self, db: AsyncSession, post_id: int, comment_id: int, user_id: uuid.UUID, value: int
    ) -> tuple[PostComment, int | None] | None:
        comment = await self.get_active(db, post_id, comment_id, lock=True)
        if comment is None:
            return None
        existing = (
            await db.scalars(
                select(PostCommentReaction).where(
                    PostCommentReaction.user_id == user_id,
                    PostCommentReaction.comment_id == comment_id,
                )
            )
        ).one_or_none()
        old = existing.reaction if existing else None
        if old == value:
            await db.delete(existing)
            new = None
        elif existing:
            existing.reaction = value
            new = value
        else:
            db.add(PostCommentReaction(user_id=user_id, comment_id=comment_id, reaction=value))
            new = value
        if old == 1:
            comment.likes -= 1
        elif old == -1:
            comment.dislikes -= 1
        if new == 1:
            comment.likes += 1
        elif new == -1:
            comment.dislikes += 1
        await db.flush()
        return comment, new

    async def soft_delete(self, db: AsyncSession, post_id: int, comment_id: int, user_id: uuid.UUID) -> bool:
        comment = await self.get_active(db, post_id, comment_id, lock=True)
        if comment is None or comment.user_id != user_id:
            return False
        comment.is_deleted = True
        comment.deleted_at = datetime.now(UTC)
        await db.flush()
        return True


post_comment_repo = PostCommentRepository()
