from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.deps.auth import get_current_user
from app.models.user import User
from app.schemas.shop import ProductOut, PurchaseIn, PurchasePage, PurchaseResultOut
from app.services import shop_service

router = APIRouter(tags=["shop"])


@router.get("/products", response_model=list[ProductOut], response_model_by_alias=True)
async def list_products(current_user: User = Depends(get_current_user)):
    return shop_service.list_products()


@router.post("/purchases", response_model=PurchaseResultOut, response_model_by_alias=True, status_code=status.HTTP_201_CREATED)
async def create_purchase(
    payload: PurchaseIn,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await shop_service.purchase(db, current_user.id, product_id=payload.product_id, request_id=payload.request_id)


@router.get("/purchases", response_model=PurchasePage, response_model_by_alias=True)
async def list_my_purchases(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await shop_service.list_purchases(db, current_user.id, limit=limit, offset=offset)
