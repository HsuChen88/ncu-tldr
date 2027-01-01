import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.deps.auth import get_current_admin
from app.models.user import User
from app.schemas.credit import CreditAdjustIn, CreditEntryOut, CreditEntryPage, CreditEntryRevokeIn, CreditUserOut, CreditUserPage
from app.services import credit_score_service

router = APIRouter(prefix="/credit", tags=["admin"])


@router.get("/users", response_model=CreditUserPage, response_model_by_alias=True)
async def list_credit_users(
    q: str | None = Query(default=None, max_length=255),
    limit: int = Query(default=25, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return await credit_score_service.list_users(db, q=q, limit=limit, offset=offset)


@router.get("/users/{user_id}", response_model=CreditUserOut, response_model_by_alias=True)
async def get_credit_user(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return await credit_score_service.get_user(db, user_id)


@router.post(
    "/users/{user_id}/adjustments",
    response_model=CreditEntryOut,
    response_model_by_alias=True,
    status_code=status.HTTP_201_CREATED,
)
async def adjust_credit(
    user_id: uuid.UUID,
    payload: CreditAdjustIn,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return await credit_score_service.admin_adjust(db, user_id, delta=payload.delta, reason=payload.reason, admin_id=admin.id)


@router.get("/ledger", response_model=CreditEntryPage, response_model_by_alias=True)
async def list_credit_ledger(
    user_id: uuid.UUID | None = Query(default=None, alias="userId"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return await credit_score_service.list_entries(db, user_id=user_id, limit=limit, offset=offset)


@router.post("/ledger/{entry_id}/revoke", response_model=CreditEntryOut, response_model_by_alias=True)
async def revoke_credit_entry(
    entry_id: int,
    payload: CreditEntryRevokeIn,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return await credit_score_service.admin_revoke(db, entry_id, reason=payload.reason, admin_id=admin.id)
