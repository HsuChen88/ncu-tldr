from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.deps.auth import get_current_user
from app.models.user import User
from app.schemas.post import BOARDS, Board, PostCreate, PostOut
from app.services.post_service import post_service

router = APIRouter()


@router.get("/boards", response_model=list[str])
async def list_boards():
    return BOARDS


@router.get("", response_model=list[PostOut])
async def list_posts(
    board: Board | None = None,
    q: str | None = Query(None, max_length=100),
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    return await post_service.list(db, board, q.strip() if q else None, limit, offset)


@router.get("/{post_id}", response_model=PostOut)
async def get_post(post_id: int = Path(ge=1), db: AsyncSession = Depends(get_db)):
    return await post_service.get(db, post_id)


@router.post("", response_model=PostOut, status_code=201)
async def create_post(data: PostCreate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    return await post_service.create(db, user, data)
