"""Points shop: purchases spend points through the ledger, once per request id."""

import asyncio
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.point_ledger_entry import PointLedgerEntry
from app.models.shop_purchase import ShopPurchase
from app.models.user import User
from app.services import shop_service
from app.services.review_points_service import admin_revoke_entry
from tests.conftest import _login


@pytest.fixture
def sf(engine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
async def user_id(sf):
    async with sf() as db, db.begin():
        user = User(email=f"{uuid.uuid4().hex[:8]}@cc.ncu.edu.tw", hashed_password="x", display_name="buyer", email_verified=True)
        db.add(user)
        await db.flush()
        uid = user.id
    yield uid
    async with sf() as db, db.begin():
        await db.execute(delete(ShopPurchase).where(ShopPurchase.user_id == uid))
        await db.execute(delete(PointLedgerEntry).where(PointLedgerEntry.user_id == uid))
        await db.execute(delete(User).where(User.id == uid))


async def _give(sf, user_id, amount: int) -> None:
    async with sf() as db, db.begin():
        db.add(PointLedgerEntry(user_id=user_id, amount=amount, reason_code="review_base"))


async def _balance(sf, user_id) -> int:
    async with sf() as db:
        stmt = select(func.coalesce(func.sum(PointLedgerEntry.amount), 0)).where(PointLedgerEntry.user_id == user_id)
        return int((await db.execute(stmt)).scalar_one())


async def _buy(sf, user_id, product_id: str = "lottery_ticket", request_id: uuid.UUID | None = None):
    async with sf() as db, db.begin():
        return await shop_service.purchase(db, user_id, product_id=product_id, request_id=request_id or uuid.uuid4())


def test_catalog_prices() -> None:
    prices = {p.id: p.price for p in shop_service.list_products()}
    assert prices == {"lottery_ticket": 50, "coupon": 100, "sticker_dolphin": 30, "sticker_books": 30, "sticker_sparkle": 30}


async def test_purchase_debits_ledger_and_records_snapshot(sf, user_id) -> None:
    await _give(sf, user_id, 120)
    result = await _buy(sf, user_id, "coupon")
    assert result.balance == 20 and await _balance(sf, user_id) == 20
    assert (result.purchase.product_name, result.purchase.price, result.purchase.kind) == ("折價券", 100, "coupon")
    async with sf() as db:
        purchase = await db.get(ShopPurchase, result.purchase.id)
        debit = await db.get(PointLedgerEntry, purchase.ledger_entry_id)
    assert (debit.amount, debit.reason_code, debit.review_id) == (-100, "shop_purchase", None)


async def test_same_request_id_charges_once(sf, user_id) -> None:
    await _give(sf, user_id, 100)
    rid = uuid.uuid4()
    first = await _buy(sf, user_id, request_id=rid)
    again = await _buy(sf, user_id, request_id=rid)
    assert first.purchase.id == again.purchase.id
    assert again.balance == 50 and await _balance(sf, user_id) == 50


async def test_insufficient_or_negative_balance_is_rejected(sf, user_id) -> None:
    await _give(sf, user_id, 40)
    with pytest.raises(HTTPException) as exc:
        await _buy(sf, user_id)
    assert (exc.value.status_code, exc.value.detail) == (409, "insufficient_points")

    # A revoked grant can push the balance below zero; nothing can be bought until it recovers.
    async with sf() as db, db.begin():
        grant = (await db.execute(select(PointLedgerEntry).where(PointLedgerEntry.user_id == user_id))).scalar_one()
        db.add(PointLedgerEntry(user_id=user_id, amount=-40, reason_code="review_base", reverses_entry_id=grant.id, revoke_source="system"))
    async with sf() as db, db.begin():
        db.add(PointLedgerEntry(user_id=user_id, amount=-30, reason_code="shop_purchase"))
    assert await _balance(sf, user_id) == -30
    with pytest.raises(HTTPException):
        await _buy(sf, user_id, "sticker_dolphin")


async def test_unknown_product_404(sf, user_id) -> None:
    with pytest.raises(HTTPException) as exc:
        await _buy(sf, user_id, "gold_bar")
    assert exc.value.status_code == 404


async def test_concurrent_purchases_cannot_overspend(sf, user_id) -> None:
    await _give(sf, user_id, 60)
    results = await asyncio.gather(_buy(sf, user_id), _buy(sf, user_id), return_exceptions=True)
    ok = [r for r in results if not isinstance(r, Exception)]
    failed = [r for r in results if isinstance(r, HTTPException)]
    assert (len(ok), len(failed)) == (1, 1)
    assert await _balance(sf, user_id) == 10


async def test_ledger_rejects_malformed_purchase_rows(sf, user_id) -> None:
    for row in (
        PointLedgerEntry(user_id=user_id, amount=30, reason_code="shop_purchase"),
        PointLedgerEntry(user_id=user_id, amount=-5, reason_code="review_base"),
    ):
        with pytest.raises(IntegrityError):
            async with sf() as db, db.begin():
                db.add(row)


async def test_admin_cannot_revoke_a_purchase(sf, user_id) -> None:
    await _give(sf, user_id, 50)
    result = await _buy(sf, user_id)
    async with sf() as db:
        purchase = await db.get(ShopPurchase, result.purchase.id)
    with pytest.raises(HTTPException) as exc:
        async with sf() as db, db.begin():
            await admin_revoke_entry(db, purchase.ledger_entry_id, admin_id=user_id, reason="refund")
    assert exc.value.status_code == 409


async def test_shop_api(client, db, verification_token) -> None:
    assert (await client.get("/api/v1/shop/products")).status_code == 401
    email = await _login(client, verification_token)
    me = (await db.execute(select(User).where(User.email == email))).scalar_one()
    products = (await client.get("/api/v1/shop/products")).json()
    assert {"id": "coupon", "name": "折價券", "kind": "coupon", "price": 100} in products

    body = {"productId": "sticker_books", "requestId": str(uuid.uuid4())}
    poor = await client.post("/api/v1/shop/purchases", json=body)
    assert (poor.status_code, poor.json()["detail"]) == (409, "insufficient_points")

    db.add(PointLedgerEntry(user_id=me.id, amount=45, reason_code="review_base"))
    await db.commit()
    bought = await client.post("/api/v1/shop/purchases", json=body)
    assert bought.status_code == 201
    assert bought.json()["balance"] == 15
    assert bought.json()["purchase"]["productName"] == "書本貼圖"

    mine = (await client.get("/api/v1/shop/purchases")).json()
    assert mine["total"] == 1 and mine["items"][0]["kind"] == "sticker"
    assert (await client.get("/api/v1/auth/me/points")).json()["balance"] == 15
    assert (await client.post("/api/v1/shop/purchases", json={"productId": "x", "requestId": "nope"})).status_code == 422

    await db.execute(delete(ShopPurchase).where(ShopPurchase.user_id == me.id))
    await db.execute(delete(PointLedgerEntry).where(PointLedgerEntry.user_id == me.id))
    await db.commit()
