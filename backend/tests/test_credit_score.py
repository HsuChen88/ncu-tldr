"""Account credit ledger: penalties, manual adjustments, clamping, revocation and the admin API."""

import asyncio
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.credit_adjustment_suggestion import CreditAdjustmentSuggestion
from app.models.credit_ledger_entry import CreditLedgerEntry
from app.models.review import Review
from app.models.user import User
from app.services import credit_score_service
from tests.conftest import _login

BASE = "/api/v1/admin"


async def _suggestion(db: AsyncSession, world: dict, status: str = "suggested") -> CreditAdjustmentSuggestion:
    review = Review(course_id=world["course_id"], user_id=world["author_id"], semester="114-1", content="t", moderation_status="collapsed")
    db.add(review)
    await db.flush()
    suggestion = CreditAdjustmentSuggestion(
        user_id=world["author_id"], review_id=review.id, review_version=1, reason_codes=["irrelevant_or_ad"], status=status
    )
    db.add(suggestion)
    await db.commit()
    return suggestion


async def _adjust(client, user_id, delta: int, reason: str = "synthetic reason"):
    return await client.post(f"{BASE}/credit/users/{user_id}/adjustments", json={"delta": delta, "reason": reason})


async def _score(client, user_id) -> int:
    return (await client.get(f"{BASE}/credit/users/{user_id}")).json()["creditScore"]


class TestAuthorization:
    async def test_non_admin_forbidden(self, client, verification_token) -> None:
        await _login(client, verification_token)
        uid = uuid.uuid4()
        assert (await client.get(f"{BASE}/credit/users")).status_code == 403
        assert (await client.get(f"{BASE}/credit/users/{uid}")).status_code == 403
        assert (await _adjust(client, uid, 5)).status_code == 403
        assert (await client.get(f"{BASE}/credit/ledger")).status_code == 403
        assert (await client.post(f"{BASE}/credit/ledger/1/revoke", json={"reason": "r"})).status_code == 403


class TestAdjustments:
    async def test_starts_at_100_and_clamps_both_ends(self, client, admin, world) -> None:
        uid = world["author_id"]
        assert await _score(client, uid) == 100
        up = (await _adjust(client, uid, 30)).json()
        assert (up["requestedDelta"], up["appliedDelta"], up["scoreAfter"]) == (30, 0, 100)
        down = await _adjust(client, uid, -70, "spam")
        assert down.status_code == 201
        body = down.json()
        assert (body["appliedDelta"], body["scoreAfter"], body["note"]) == (-70, 30, "spam")
        assert (body["createdByUserId"], body["createdByDisplayName"], body["userDisplayName"]) == (
            str(admin.id),
            admin.display_name,
            "author",
        )
        floor = (await _adjust(client, uid, -100)).json()
        assert (floor["appliedDelta"], floor["scoreAfter"]) == (-30, 0)
        back = (await _adjust(client, uid, 25)).json()
        assert (back["appliedDelta"], back["scoreAfter"]) == (25, 25)
        assert await _score(client, uid) == 25

    async def test_validation(self, client, admin, world) -> None:
        uid = world["author_id"]
        assert (await _adjust(client, uid, 0)).status_code == 422
        assert (await _adjust(client, uid, 101)).status_code == 422
        assert (await _adjust(client, uid, -101)).status_code == 422
        assert (await _adjust(client, uid, 5, "   ")).status_code == 422
        resp = await client.post(f"{BASE}/credit/users/{uid}/adjustments", json={"delta": 5})
        assert resp.status_code == 422
        assert (await _adjust(client, uuid.uuid4(), -5)).status_code == 404
        assert (await client.get(f"{BASE}/credit/users/{uuid.uuid4()}")).status_code == 404

    async def test_revoke_undoes_what_was_applied(self, client, admin, world) -> None:
        uid = world["author_id"]
        first = (await _adjust(client, uid, -50)).json()
        capped = (await _adjust(client, uid, 80)).json()  # 50 -> 100, applied +50
        assert capped["appliedDelta"] == 50
        resp = await client.post(f"{BASE}/credit/ledger/{capped['id']}/revoke", json={"reason": "mistake"})
        assert resp.status_code == 200
        reversal = resp.json()
        assert (reversal["reversesEntryId"], reversal["requestedDelta"], reversal["scoreAfter"], reversal["note"]) == (
            capped["id"],
            -50,
            50,
            "mistake",
        )
        assert (await client.post(f"{BASE}/credit/ledger/{capped['id']}/revoke", json={"reason": "again"})).status_code == 409
        assert (await client.post(f"{BASE}/credit/ledger/{reversal['id']}/revoke", json={"reason": "r"})).status_code == 409
        assert (await client.post(f"{BASE}/credit/ledger/{first['id']}/revoke", json={"reason": " "})).status_code == 422
        assert (await client.post(f"{BASE}/credit/ledger/99999999/revoke", json={"reason": "r"})).status_code == 404
        ledger = (await client.get(f"{BASE}/credit/ledger", params={"userId": str(uid)})).json()
        assert ledger["total"] == 3
        assert [e["id"] for e in ledger["items"]] == [reversal["id"], capped["id"], first["id"]]
        assert [e["isReversed"] for e in ledger["items"]] == [False, True, False]

    async def test_concurrent_adjustments_apply_in_order(self, engine, world) -> None:
        sf = async_sessionmaker(engine, expire_on_commit=False)
        uid = world["author_id"]

        async def _one() -> None:
            async with sf() as db, db.begin():
                await credit_score_service.admin_adjust(db, uid, delta=-30, reason="r", admin_id=uid)

        await asyncio.gather(*(_one() for _ in range(4)))
        async with sf() as db:
            rows = (
                await db.execute(select(CreditLedgerEntry).where(CreditLedgerEntry.user_id == uid).order_by(CreditLedgerEntry.id))
            ).scalars()
            assert [(r.applied_delta, r.score_after) for r in rows] == [(-30, 70), (-30, 40), (-30, 10), (-10, 0)]


class TestPenalties:
    async def test_confirm_deducts_and_revoke_restores(self, client, db, admin, world) -> None:
        uid = world["author_id"]
        s = await _suggestion(db, world)
        assert (await client.post(f"{BASE}/credit-suggestions/{s.id}/confirm", json={"note": "ad"})).status_code == 200
        assert await _score(client, uid) == 80
        entry = (await client.get(f"{BASE}/credit/ledger", params={"userId": str(uid)})).json()["items"][0]
        assert (entry["reasonCode"], entry["appliedDelta"], entry["suggestionId"], entry["reviewId"], entry["note"]) == (
            "penalty",
            -20,
            s.id,
            s.review_id,
            "ad",
        )
        # Penalties are undone from the suggestion, not the ledger.
        assert (await client.post(f"{BASE}/credit/ledger/{entry['id']}/revoke", json={"reason": "r"})).status_code == 409
        resp = await client.post(f"{BASE}/credit-suggestions/{s.id}/revoke", json={"reason": "appeal upheld"})
        assert resp.status_code == 200
        assert await _score(client, uid) == 100
        reversal = (await client.get(f"{BASE}/credit/ledger", params={"userId": str(uid)})).json()["items"][0]
        assert (reversal["reversesEntryId"], reversal["appliedDelta"], reversal["note"]) == (entry["id"], 20, "appeal upheld")
        credit = (await client.get(f"{BASE}/users/{uid}/credit")).json()
        assert (credit["confirmedPenalties"], credit["creditScore"]) == (0, 100)

    async def test_reject_writes_nothing(self, client, db, admin, world) -> None:
        s = await _suggestion(db, world)
        assert (await client.post(f"{BASE}/credit-suggestions/{s.id}/reject")).status_code == 200
        ledger = (await client.get(f"{BASE}/credit/ledger", params={"userId": str(world["author_id"])})).json()
        assert ledger["total"] == 0

    async def test_manual_accept_restores_confirmed_penalty(self, client, db, admin, world) -> None:
        uid = world["author_id"]
        s = await _suggestion(db, world)
        await client.post(f"{BASE}/credit-suggestions/{s.id}/confirm")
        resp = await client.post(
            f"{BASE}/review-moderation/{s.review_id}/decision", json={"status": "accepted", "reviewVersion": 1, "note": "fine"}
        )
        assert resp.status_code == 200
        assert await _score(client, uid) == 100
        reversal = (await client.get(f"{BASE}/credit/ledger", params={"userId": str(uid)})).json()["items"][0]
        assert reversal["note"] == "manual_decision:accepted: fine"

    async def test_revoked_penalty_gives_back_only_what_it_took(self, client, db, admin, world) -> None:
        uid = world["author_id"]
        await _adjust(client, uid, -90)  # 10
        s = await _suggestion(db, world)
        await client.post(f"{BASE}/credit-suggestions/{s.id}/confirm")  # 10 -> 0, applied -10
        await client.post(f"{BASE}/credit-suggestions/{s.id}/revoke", json={"reason": "r"})
        assert await _score(client, uid) == 10

    async def test_suggestion_deducts_at_most_once(self, db, world) -> None:
        s = await _suggestion(db, world, "confirmed")
        for _ in range(2):
            db.add(
                CreditLedgerEntry(
                    user_id=world["author_id"],
                    reason_code="penalty",
                    requested_delta=-20,
                    applied_delta=-20,
                    score_after=80,
                    suggestion_id=s.id,
                )
            )
        with pytest.raises(IntegrityError):
            await db.flush()
        await db.rollback()

    async def test_adjustment_needs_note(self, db, world) -> None:
        db.add(
            CreditLedgerEntry(
                user_id=world["author_id"], reason_code="admin_adjustment", requested_delta=5, applied_delta=0, score_after=100
            )
        )
        with pytest.raises(IntegrityError):
            await db.flush()
        await db.rollback()


class TestUserList:
    async def test_lowest_first_with_fuzzy_search(self, client, db, admin, world) -> None:
        tag = uuid.uuid4().hex[:8]
        low = User(email=f"low-{tag}@cc.ncu.edu.tw", hashed_password="x", display_name=f"Low_{tag}", email_verified=True)
        mid = User(email=f"mid-{tag}@cc.ncu.edu.tw", hashed_password="x", display_name=f"Mid_{tag}", email_verified=True)
        fresh = User(email=f"new-{tag}@cc.ncu.edu.tw", hashed_password="x", display_name=f"New_{tag}", email_verified=True)
        db.add_all([low, mid, fresh])
        await db.commit()
        await _adjust(client, low.id, -60)
        await _adjust(client, mid.id, -10)
        body = (await client.get(f"{BASE}/credit/users", params={"q": tag})).json()
        assert body["total"] == 3
        assert [(u["displayName"], u["creditScore"]) for u in body["items"]] == [
            (f"Low_{tag}", 40),
            (f"Mid_{tag}", 90),
            (f"New_{tag}", 100),
        ]
        assert body["items"][0]["email"] == f"low-{tag}@cc.ncu.edu.tw"
        assert body["items"][0]["lastChangedAt"] is not None
        assert body["items"][2]["lastChangedAt"] is None
        by_email = (await client.get(f"{BASE}/credit/users", params={"q": f"MID-{tag}@"})).json()
        assert [u["displayName"] for u in by_email["items"]] == [f"Mid_{tag}"]
        # LIKE wildcards in the query are literal.
        assert (await client.get(f"{BASE}/credit/users", params={"q": f"{tag[:4]}%{tag[4:]}"})).json()["total"] == 0
        paged = (await client.get(f"{BASE}/credit/users", params={"q": tag, "limit": 1, "offset": 1})).json()
        assert [u["displayName"] for u in paged["items"]] == [f"Mid_{tag}"]

    async def test_counts_live_suggestions(self, client, db, admin, world) -> None:
        await _suggestion(db, world)
        confirmed = await _suggestion(db, world)
        await client.post(f"{BASE}/credit-suggestions/{confirmed.id}/confirm")
        body = (await client.get(f"{BASE}/credit/users/{world['author_id']}")).json()
        assert (body["confirmedPenalties"], body["suggestedPenalties"], body["creditScore"]) == (1, 1, 80)
