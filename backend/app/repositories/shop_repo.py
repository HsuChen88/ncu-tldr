import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.shop_purchase import ShopPurchase
from app.models.user import User


class ShopRepository:
    async def lock_user(self, db: AsyncSession, user_id: uuid.UUID) -> bool:
        """Serialize one user's purchases so two cannot spend the same balance."""
        result = await db.execute(select(User.id).where(User.id == user_id).with_for_update())
        return result.scalar_one_or_none() is not None

    async def get_by_request(self, db: AsyncSession, user_id: uuid.UUID, request_id: uuid.UUID) -> ShopPurchase | None:
        result = await db.execute(select(ShopPurchase).where(ShopPurchase.user_id == user_id, ShopPurchase.request_id == request_id))
        return result.scalar_one_or_none()

    async def add(self, db: AsyncSession, purchase: ShopPurchase) -> ShopPurchase:
        db.add(purchase)
        await db.flush()
        return purchase

    async def list_for_user(self, db: AsyncSession, user_id: uuid.UUID, *, limit: int, offset: int) -> tuple[list[ShopPurchase], int]:
        stmt = (
            select(ShopPurchase)
            .where(ShopPurchase.user_id == user_id)
            .order_by(ShopPurchase.created_at.desc(), ShopPurchase.id.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list((await db.execute(stmt)).scalars().all())
        total = (await db.execute(select(func.count()).select_from(ShopPurchase).where(ShopPurchase.user_id == user_id))).scalar_one()
        return items, int(total)


shop_repo = ShopRepository()
