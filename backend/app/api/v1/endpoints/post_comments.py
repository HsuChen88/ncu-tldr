from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.deps.auth import get_current_user, get_optional_user
from app.models.user import User
from app.schemas.post_comment import PostCommentCreate
from app.schemas.reaction import ReactionRequest, ReactionResponse
from app.schemas.review import CourseCommentOut
from app.services.post_comment_service import post_comment_service

router = APIRouter()


@router.get("/{post_id}/comments", response_model=list[CourseCommentOut])
async def list_post_comments(
    post_id: int = Path(ge=1),
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    return await post_comment_service.list(db, post_id, user)


@router.post("/{post_id}/comments", response_model=CourseCommentOut, status_code=201)
async def create_post_comment(
    data: PostCommentCreate,
    post_id: int = Path(ge=1),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await post_comment_service.create(db, post_id, user, data)


@router.post("/{post_id}/comments/{comment_id}/react", response_model=ReactionResponse)
async def react_to_post_comment(
    data: ReactionRequest,
    post_id: int = Path(ge=1),
    comment_id: int = Path(ge=1),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await post_comment_service.react(db, post_id, comment_id, user, data.reaction)


@router.delete("/{post_id}/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post_comment(
    post_id: int = Path(ge=1),
    comment_id: int = Path(ge=1),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await post_comment_service.delete(db, post_id, comment_id, user)
