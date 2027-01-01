import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.deps.auth import get_current_admin
from app.models.user import User
from app.schemas.points import AdminPointEntryOut, AdminPointEntryPage, PointRevokeIn
from app.services import review_points_service

router = APIRouter(tags=["admin"])


@router.get("/points/ledger", response_model=AdminPointEntryPage, response_model_by_alias=True)
async def list_point_ledger(
    user_id: uuid.UUID | None = Query(default=None, alias="userId"),
    review_id: int | None = Query(default=None, alias="reviewId"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return await review_points_service.list_admin_entries(db, user_id=user_id, review_id=review_id, limit=limit, offset=offset)


@router.post("/points/ledger/{entry_id}/revoke", response_model=AdminPointEntryOut, response_model_by_alias=True)
async def revoke_point_entry(
    entry_id: int,
    payload: PointRevokeIn,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    reversal = await review_points_service.admin_revoke_entry(db, entry_id, admin_id=admin.id, reason=payload.reason)
    return AdminPointEntryOut.model_validate(reversal)
