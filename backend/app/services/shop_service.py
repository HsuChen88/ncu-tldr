"""Points shop: a fixed catalog bought with review points. Rules: docs/ai_review_trust_design.md."""

import logging
import uuid
from dataclasses import dataclass

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.point_ledger_entry import PointLedgerEntry
from app.models.shop_purchase import ShopPurchase
from app.repositories.point_ledger_repo import point_ledger_repo
from app.repositories.shop_repo import shop_repo
from app.schemas.shop import ProductOut, PurchaseOut, PurchasePage, PurchaseResultOut

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Product:
    id: str
    name: str
    kind: str
    price: int


#: Unlimited stock and no per-user limit for now; prices are product decisions.
CATALOG: dict[str, Product] = {
    p.id: p
    for p in (
        Product("lottery_ticket", "抽獎券", "ticket", 50),
        Product("coupon", "折價券", "coupon", 100),
        Product("sticker_dolphin", "海豚貼圖", "sticker", 30),
        Product("sticker_books", "書本貼圖", "sticker", 30),
        Product("sticker_sparkle", "閃亮貼圖", "sticker", 30),
    )
}

INSUFFICIENT_POINTS = "insufficient_points"


def list_products() -> list[ProductOut]:
    return [ProductOut(id=p.id, name=p.name, kind=p.kind, price=p.price) for p in CATALOG.values()]


def _out(purchase: ShopPurchase) -> PurchaseOut:
    product = CATALOG.get(purchase.product_id)
    return PurchaseOut.model_validate(purchase).model_copy(update={"kind": product.kind if product else None})


async def purchase(db: AsyncSession, user_id: uuid.UUID, *, product_id: str, request_id: uuid.UUID) -> PurchaseResultOut:
    """Spend points on one product. Idempotent per ``request_id``; does not commit."""
    product = CATALOG.get(product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Product {product_id} not found")
    if not await shop_repo.lock_user(db, user_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    existing = await shop_repo.get_by_request(db, user_id, request_id)
    if existing is not None:
        return PurchaseResultOut(purchase=_out(existing), balance=await point_ledger_repo.balance(db, user_id))

    balance = await point_ledger_repo.balance(db, user_id)
    if balance < product.price:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=INSUFFICIENT_POINTS)

    debit = await point_ledger_repo.add(db, PointLedgerEntry(user_id=user_id, amount=-product.price, reason_code="shop_purchase"))
    bought = await shop_repo.add(
        db,
        ShopPurchase(
            user_id=user_id,
            product_id=product.id,
            product_name=product.name,
            price=product.price,
            ledger_entry_id=debit.id,
            request_id=request_id,
        ),
    )
    logger.info("Shop purchase user_id=%s product=%s price=%s purchase_id=%s", user_id, product.id, product.price, bought.id)
    return PurchaseResultOut(purchase=_out(bought), balance=balance - product.price)


async def list_purchases(db: AsyncSession, user_id: uuid.UUID, *, limit: int, offset: int) -> PurchasePage:
    items, total = await shop_repo.list_for_user(db, user_id, limit=limit, offset=offset)
    return PurchasePage(items=[_out(p) for p in items], total=total)
