from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.post import Post
from app.models.user import User
from app.repositories.post_repo import post_repo
from app.schemas.post import PostCreate, PostOut


def to_out(post: Post) -> PostOut:
    return PostOut(
        id=post.id,
        board=post.board,
        title=post.title,
        content=post.content,
        author="範例文章" if post.is_demo else (post.user.display_name if post.user else "已刪除的使用者"),
        is_demo=post.is_demo,
        created_at=post.created_at,
    )


class PostService:
    async def list(self, db: AsyncSession, board: str | None, keyword: str | None, limit: int, offset: int) -> list[PostOut]:
        return [to_out(post) for post in await post_repo.list(db, board, keyword, limit, offset)]

    async def get(self, db: AsyncSession, post_id: int) -> PostOut:
        post = await post_repo.get(db, post_id)
        if post is None:
            raise HTTPException(404, "找不到這篇文章")
        return to_out(post)

    async def create(self, db: AsyncSession, user: User, data: PostCreate) -> PostOut:
        post = await post_repo.create(db, user.id, data)
        await db.commit()
        return to_out(post)


post_service = PostService()
