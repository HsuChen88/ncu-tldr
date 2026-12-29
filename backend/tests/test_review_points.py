"""Review points ledger: grants follow review state, revocations are new rows, admin can revoke."""

import uuid
from collections.abc import AsyncIterator
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.course import Course
from app.models.point_ledger_entry import PointLedgerEntry
from app.models.review import Review
from app.models.review_moderation_job import ReviewModerationJob
from app.models.user import User
from app.schemas.review import ReviewCreate, ReviewUpdate
from app.services.review_points_service import (
    admin_revoke_entry,
    backfill_review_points,
    credit_score,
    reconcile_review_points,
)
from app.services.review_service import review_service
from tests.conftest import _login

SPECIFIC = {"course_related_info": {"answer": "yes", "confidence": 0.95, "reason": "synthetic"}}
NOT_SPECIFIC = {"course_related_info": {"answer": "no", "confidence": 0.95, "reason": "synthetic"}}
UNSURE_SPECIFIC = {"course_related_info": {"answer": "yes", "confidence": 0.6, "reason": "synthetic"}}


@pytest.fixture
def sf(engine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


def _user(name: str) -> User:
    return User(email=f"{uuid.uuid4().hex[:8]}@cc.ncu.edu.tw", hashed_password="x", display_name=name, email_verified=True)


@pytest_asyncio.fixture
async def w(sf) -> AsyncIterator[SimpleNamespace]:
    async with sf() as db, db.begin():
        a, b = _user("a"), _user("b")
        course = Course(
            class_no=f"PT-{uuid.uuid4()}", subject_code="PT", section="A", teacher_key="", title="Points", credit=3, course_type="ELECTIVE"
        )
        db.add_all([a, b, course])
        await db.flush()
        ns = SimpleNamespace(a=a.id, b=b.id, course_id=course.id)
    yield ns
    async with sf() as db, db.begin():
        await db.execute(delete(PointLedgerEntry).where(PointLedgerEntry.user_id.in_([ns.a, ns.b])))
        await db.execute(delete(Course).where(Course.id == ns.course_id))
        await db.execute(delete(User).where(User.id.in_([ns.a, ns.b])))


async def _accepted(sf, w, user_id, *, judgments: dict | None = SPECIFIC, content: str = "具體的課程心得", status: str = "accepted") -> int:
    """An accepted review with a succeeded job for version 1, reconciled like the worker does."""
    async with sf() as db, db.begin():
        review = Review(
            course_id=w.course_id,
            user_id=user_id,
            semester="114-1",
            content=content,
            moderation_status=status,
            moderated_version=1,
        )
        db.add(review)
        await db.flush()
        if judgments is not None and status != "pending":
            db.add(
                ReviewModerationJob(
                    review_id=review.id,
                    review_version=1,
                    idempotency_key=f"review:{review.id}:v1",
                    status="succeeded",
                    outcome=status,
                    judgments=judgments,
                )
            )
        await reconcile_review_points(db, review)
        return review.id


async def _set(sf, review_id: int, **values):
    async with sf() as db, db.begin():
        review = await db.get(Review, review_id)
        for k, v in values.items():
            setattr(review, k, v)
        return await reconcile_review_points(db, review)


async def _live(sf, review_id: int) -> dict[str, int]:
    async with sf() as db:
        rows = (await db.execute(select(PointLedgerEntry).where(PointLedgerEntry.review_id == review_id))).scalars().all()
    reversed_ids = {r.reverses_entry_id for r in rows if r.reverses_entry_id}
    return {r.reason_code: r.amount for r in rows if r.reverses_entry_id is None and r.id not in reversed_ids}


async def _balance(sf, user_id) -> int:
    async with sf() as db:
        stmt = select(func.coalesce(func.sum(PointLedgerEntry.amount), 0)).where(PointLedgerEntry.user_id == user_id)
        return int((await db.execute(stmt)).scalar_one())


async def _count(sf, review_id: int) -> int:
    async with sf() as db:
        return (await db.execute(select(func.count()).where(PointLedgerEntry.review_id == review_id))).scalar_one()


async def test_first_specific_review_stacks_all_three(sf, w) -> None:
    rid = await _accepted(sf, w, w.a)
    assert await _live(sf, rid) == {"review_base": 5, "review_specific": 20, "first_writer": 15}
    assert await _balance(sf, w.a) == 40


async def test_specific_needs_confident_yes(sf, w) -> None:
    first = await _accepted(sf, w, w.a, judgments=NOT_SPECIFIC)
    assert await _live(sf, first) == {"review_base": 5, "first_writer": 15}
    second = await _accepted(sf, w, w.b, judgments=UNSURE_SPECIFIC)
    assert await _live(sf, second) == {"review_base": 5}


async def test_second_review_in_course_gets_no_first_writer(sf, w) -> None:
    await _accepted(sf, w, w.a)
    rid = await _accepted(sf, w, w.b)
    assert await _live(sf, rid) == {"review_base": 5, "review_specific": 20}


async def test_pending_needs_review_and_collapsed_earn_nothing(sf, w) -> None:
    for status in ("pending", "needs_review", "collapsed"):
        rid = await _accepted(sf, w, w.a, status=status)
        assert await _live(sf, rid) == {}
    assert await _balance(sf, w.a) == 0


async def test_reconcile_is_idempotent(sf, w) -> None:
    rid = await _accepted(sf, w, w.a)
    before = await _count(sf, rid)
    result = await _set(sf, rid)
    assert (result.granted, result.revoked) == ([], [])
    assert await _count(sf, rid) == before


async def test_collapse_revokes_with_reversal_rows(sf, w) -> None:
    rid = await _accepted(sf, w, w.a)
    result = await _set(sf, rid, moderation_status="collapsed")
    assert sorted(result.revoked) == ["first_writer", "review_base", "review_specific"]
    assert await _live(sf, rid) == {}
    assert await _balance(sf, w.a) == 0
    assert await _count(sf, rid) == 6  # three grants + three reversals; nothing updated in place


async def test_delete_revokes(sf, w) -> None:
    rid = await _accepted(sf, w, w.a)
    await _set(sf, rid, is_deleted=True)
    assert await _balance(sf, w.a) == 0


async def test_first_writer_frees_up_when_holder_loses_it(sf, w) -> None:
    holder = await _accepted(sf, w, w.a)
    await _set(sf, holder, moderation_status="collapsed")
    rid = await _accepted(sf, w, w.b)
    assert "first_writer" in await _live(sf, rid)


async def test_edit_revokes_then_regrants_for_new_version(sf, w) -> None:
    rid = await _accepted(sf, w, w.a)
    await _set(sf, rid, version=2, moderation_status="pending")
    assert await _balance(sf, w.a) == 0
    async with sf() as db, db.begin():
        db.add(
            ReviewModerationJob(review_id=rid, review_version=2, idempotency_key=f"review:{rid}:v2", status="succeeded", judgments=SPECIFIC)
        )
    await _set(sf, rid, moderation_status="accepted", moderated_version=2)
    assert await _live(sf, rid) == {"review_base": 5, "review_specific": 20, "first_writer": 15}
    assert await _balance(sf, w.a) == 40


async def test_rating_only_review_gets_base_only(sf, w) -> None:
    rid = await _accepted(sf, w, w.a, judgments=None, content="", status="not_required")
    assert await _live(sf, rid) == {"review_base": 5}


async def test_admin_revoke_blocks_regrant_for_same_version(sf, w) -> None:
    rid = await _accepted(sf, w, w.a)
    async with sf() as db:
        grant = (
            await db.execute(
                select(PointLedgerEntry).where(PointLedgerEntry.review_id == rid, PointLedgerEntry.reason_code == "review_specific")
            )
        ).scalar_one()
    admin_id = w.b
    async with sf() as db, db.begin():
        reversal = await admin_revoke_entry(db, grant.id, admin_id=admin_id, reason="not specific")
        assert (reversal.amount, reversal.revoke_source, reversal.note) == (-20, "admin", "not specific")
    result = await _set(sf, rid)
    assert result.granted == []
    assert await _live(sf, rid) == {"review_base": 5, "first_writer": 15}

    from fastapi import HTTPException

    async with sf() as db, db.begin():
        with pytest.raises(HTTPException) as again:
            await admin_revoke_entry(db, grant.id, admin_id=admin_id, reason="again")
    assert again.value.status_code == 409
    async with sf() as db, db.begin():
        with pytest.raises(HTTPException) as reversal_revoke:
            await admin_revoke_entry(db, reversal.id, admin_id=admin_id, reason="no")
    assert reversal_revoke.value.status_code == 409


async def test_a_grant_cannot_be_reversed_twice(sf, w) -> None:
    rid = await _accepted(sf, w, w.a, judgments=NOT_SPECIFIC)
    await _set(sf, rid, moderation_status="collapsed")
    async with sf() as db:
        reversal = (
            (
                await db.execute(
                    select(PointLedgerEntry).where(PointLedgerEntry.review_id == rid, PointLedgerEntry.reverses_entry_id.is_not(None))
                )
            )
            .scalars()
            .first()
        )
    with pytest.raises(IntegrityError):
        async with sf() as db, db.begin():
            db.add(
                PointLedgerEntry(
                    user_id=w.a,
                    amount=-5,
                    reason_code=reversal.reason_code,
                    reverses_entry_id=reversal.reverses_entry_id,
                    revoke_source="system",
                )
            )


async def test_backfill_gives_first_writer_to_oldest_and_reruns_cleanly(sf, w) -> None:
    async with sf() as db, db.begin():
        older = Review(
            course_id=w.course_id, user_id=w.a, semester="114-1", content="舊", moderation_status="accepted", moderated_version=1
        )
        db.add(older)
        await db.flush()
        newer = Review(
            course_id=w.course_id, user_id=w.b, semester="114-1", content="新", moderation_status="accepted", moderated_version=1
        )
        db.add(newer)
        await db.flush()
        older_id, newer_id = older.id, newer.id

    dry = await backfill_review_points(sf, dry_run=True)
    assert await _balance(sf, w.a) == 0

    real = await backfill_review_points(sf)
    assert (dry["granted"], dry["points"]) == (real["granted"], real["points"])
    assert await _live(sf, older_id) == {"review_base": 5, "first_writer": 15}
    assert await _live(sf, newer_id) == {"review_base": 5}
    again = await backfill_review_points(sf)
    assert (again["granted"], again["revoked"]) == (0, 0)


def test_credit_score_floor() -> None:
    assert [credit_score(n) for n in (0, 1, 4, 5, 9)] == [100, 80, 20, 0, 0]


class TestReviewServiceHooks:
    async def test_create_edit_delete(self, sf, w) -> None:
        arq = AsyncMock()
        async with sf() as db:
            user = await db.get(User, w.a)
            out = await review_service.create_review(db, w.course_id, user, ReviewCreate(semester="114-1", ratings={"gain": 4}), arq)
        assert await _live(sf, out.id) == {"review_base": 5}

        async with sf() as db:
            user = await db.get(User, w.a)
            await review_service.update_review(
                db, course_id=w.course_id, review_id=out.id, user=user, data=ReviewUpdate(content="補上文字"), arq=arq
            )
        assert await _live(sf, out.id) == {}  # now text, pending re-review

        await _set(sf, out.id, moderation_status="not_required", content=None, moderated_version=2)
        async with sf() as db:
            user = await db.get(User, w.a)
            await review_service.soft_delete_review(db, course_id=w.course_id, review_id=out.id, user=user)
            await db.commit()
        assert await _balance(sf, w.a) == 0


class TestApi:
    async def test_admin_ledger_list_revoke_and_my_points(self, client, db, admin, verification_token) -> None:
        resp = await client.get("/api/v1/admin/points/ledger")
        assert resp.status_code == 200
        assert {"items", "total"} <= resp.json().keys()

        # Grant points to the logged-in admin's own review so /me/points has data.
        course = Course(
            class_no=f"PTA-{uuid.uuid4()}",
            subject_code="PTA",
            section="A",
            teacher_key="",
            title="Points API",
            credit=3,
            course_type="ELECTIVE",
        )
        db.add(course)
        await db.flush()
        review = Review(
            course_id=course.id, user_id=admin.id, semester="114-1", content="t", moderation_status="accepted", moderated_version=1
        )
        db.add(review)
        await db.flush()
        await reconcile_review_points(db, review)
        await db.commit()

        listed = (await client.get("/api/v1/admin/points/ledger", params={"userId": str(admin.id)})).json()
        assert listed["total"] == 2
        grant = next(i for i in listed["items"] if i["reasonCode"] == "review_base")
        assert (grant["userDisplayName"], grant["courseTitle"], grant["isRevoked"]) == ("adm", "Points API", False)

        revoked = await client.post(f"/api/v1/admin/points/ledger/{grant['id']}/revoke", json={"reason": "audit"})
        assert revoked.status_code == 200
        assert (revoked.json()["amount"], revoked.json()["revokeSource"], revoked.json()["reversesEntryId"]) == (-5, "admin", grant["id"])
        assert (await client.post(f"/api/v1/admin/points/ledger/{grant['id']}/revoke", json={"reason": "x"})).status_code == 409
        assert (await client.post("/api/v1/admin/points/ledger/999999999/revoke", json={"reason": "x"})).status_code == 404
        assert (await client.post(f"/api/v1/admin/points/ledger/{grant['id']}/revoke", json={"reason": ""})).status_code == 422

        mine = (await client.get("/api/v1/auth/me/points")).json()
        assert mine["balance"] == 15
        assert mine["total"] == 3
        assert "note" not in mine["entries"][0] and "userId" not in mine["entries"][0]

        await db.execute(delete(PointLedgerEntry).where(PointLedgerEntry.user_id == admin.id))
        await db.execute(delete(Course).where(Course.id == course.id))
        await db.commit()

    async def test_non_admin_cannot_use_ledger(self, client, verification_token) -> None:
        await _login(client, verification_token)
        assert (await client.get("/api/v1/admin/points/ledger")).status_code == 403
        assert (await client.post("/api/v1/admin/points/ledger/1/revoke", json={"reason": "x"})).status_code == 403
        assert (await client.get("/api/v1/auth/me/points")).status_code == 200
