from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.post_comment import PostComment
from app.models.user import User
from app.repositories.post_comment_repo import post_comment_repo
from app.repositories.post_repo import post_repo
from app.schemas.post_comment import PostCommentCreate
from app.schemas.reaction import ReactionResponse
from app.schemas.review import CourseCommentOut


def to_out(comment: PostComment, user_id: str | None = None, reaction: int | None = None) -> CourseCommentOut:
    deleted = comment.is_deleted
    return CourseCommentOut(
        id=comment.id,
        user="Anonymous" if deleted or comment.user is None else comment.user.display_name,
        title="",
        content="此留言已刪除" if deleted else comment.content,
        date=comment.created_at.isoformat(),
        likes=0 if deleted else comment.likes,
        dislikes=0 if deleted else comment.dislikes,
        parent_id=comment.parent_id,
        is_deleted=deleted,
        can_delete=not deleted and user_id is not None and str(comment.user_id) == user_id,
        user_reaction=None if deleted else ("like" if reaction == 1 else "dislike" if reaction == -1 else None),
    )


class PostCommentService:
    async def ensure_post(self, db: AsyncSession, post_id: int) -> None:
        if await post_repo.get(db, post_id) is None:
            raise HTTPException(404, "找不到這篇文章")

    async def list(self, db: AsyncSession, post_id: int, user: User | None) -> list[CourseCommentOut]:
        await self.ensure_post(db, post_id)
        comments = await post_comment_repo.list_by_post(db, post_id)
        reactions = await post_comment_repo.reactions_for_user(db, user.id, [c.id for c in comments]) if user else {}
        return [to_out(comment, str(user.id) if user else None, reactions.get(comment.id)) for comment in comments]

    async def create(self, db: AsyncSession, post_id: int, user: User, data: PostCommentCreate) -> CourseCommentOut:
        await self.ensure_post(db, post_id)
        if data.parent_id is not None and await post_comment_repo.get_active(db, post_id, data.parent_id) is None:
            raise HTTPException(404, "找不到可回覆的留言")
        comment = await post_comment_repo.create(db, post_id, user.id, data.content, data.parent_id)
        return to_out(comment, str(user.id))

    async def react(self, db: AsyncSession, post_id: int, comment_id: int, user: User, reaction: str) -> ReactionResponse:
        result = await post_comment_repo.react(db, post_id, comment_id, user.id, 1 if reaction == "like" else -1)
        if result is None:
            raise HTTPException(404, "找不到這則留言")
        comment, new = result
        return ReactionResponse(
            likes=comment.likes, dislikes=comment.dislikes, user_reaction="like" if new == 1 else "dislike" if new == -1 else None
        )

    async def delete(self, db: AsyncSession, post_id: int, comment_id: int, user: User) -> None:
        if not await post_comment_repo.soft_delete(db, post_id, comment_id, user.id):
            raise HTTPException(404, "找不到可刪除的留言")


post_comment_service = PostCommentService()
