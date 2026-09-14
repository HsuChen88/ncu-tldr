import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.post import Post
from app.schemas.post import PostCreate


class PostRepository:
    async def list(self, db: AsyncSession, board: str | None, keyword: str | None, limit: int, offset: int) -> list[Post]:
        query = select(Post)
        if board is not None:
            query = query.where(Post.board == board)
        if keyword:
            pattern = "%{}%".format(keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_"))
            query = query.where(or_(Post.title.ilike(pattern), Post.content.ilike(pattern)))
        result = await db.scalars(query.order_by(Post.created_at.desc(), Post.id.desc()).limit(limit).offset(offset))
        return list(result.all())

    async def get(self, db: AsyncSession, post_id: int) -> Post | None:
        return await db.get(Post, post_id)

    async def create(self, db: AsyncSession, user_id: uuid.UUID, data: PostCreate) -> Post:
        post = Post(**data.model_dump(), user_id=user_id, is_demo=False)
        db.add(post)
        await db.flush()
        await db.refresh(post, attribute_names=["user"])
        return post


post_repo = PostRepository()
