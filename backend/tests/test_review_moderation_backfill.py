import uuid
from collections.abc import AsyncIterator
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.security import hash_password
from app.models.course import Course
from app.models.review import Review
from app.models.review_moderation_job import ReviewModerationJob
from app.models.user import User
from app.services.review_moderation_service import MODERATION_TASK_NAME, backfill_moderation_jobs


@pytest.fixture
def sf(engine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest_asyncio.fixture
async def world(sf) -> AsyncIterator[SimpleNamespace]:
    # The backfill selects across the whole table, so drop rows other tests left committed.
    async with sf() as db, db.begin():
        await db.execute(delete(Review))
    async with sf() as db, db.begin():
        user = User(
            email=f"{uuid.uuid4().hex[:8]}@cc.ncu.edu.tw",
            hashed_password=hash_password("pw"),
            display_name="backfill tester",
            email_verified=True,
        )
        course = Course(
            class_no=f"BF-{uuid.uuid4()}",
            subject_code="BF",
            section="A",
            teacher_key="",
            title="Synthetic",
            credit=3,
            course_type="ELECTIVE",
        )
        db.add_all([user, course])
        await db.flush()
        ns = SimpleNamespace(user_id=user.id, course_id=course.id, review_ids=[])
    yield ns
    async with sf() as db, db.begin():
        await db.execute(delete(Course).where(Course.id == ns.course_id))
        await db.execute(delete(User).where(User.id == ns.user_id))


async def _add_review(sf, world, *, content: str | None = "Synthetic text", status: str = "pending", deleted: bool = False) -> int:
    async with sf() as db, db.begin():
        review = Review(
            course_id=world.course_id,
            user_id=world.user_id,
            semester=f"s{len(world.review_ids)}",
            content=content,
            moderation_status=status,
            is_deleted=deleted,
        )
        db.add(review)
        await db.flush()
        world.review_ids.append(review.id)
        return review.id


async def _jobs(sf, world) -> list[ReviewModerationJob]:
    async with sf() as db:
        result = await db.execute(
            select(ReviewModerationJob).where(ReviewModerationJob.review_id.in_(world.review_ids)).order_by(ReviewModerationJob.id)
        )
        return list(result.scalars())


async def _backfill(sf, arq: AsyncMock | None = None, **kw) -> tuple[dict[str, int], AsyncMock]:
    arq = arq or AsyncMock()
    return await backfill_moderation_jobs(sf, arq, **kw), arq


async def test_creates_and_enqueues_job(sf, world) -> None:
    review_id = await _add_review(sf, world)
    counts, arq = await _backfill(sf)

    assert counts == {"candidates": 1, "created": 1, "enqueued": 1, "enqueue_failed": 0}
    (job,) = await _jobs(sf, world)
    assert (job.review_id, job.review_version, job.status) == (review_id, 1, "pending")
    assert job.enqueued_at is not None
    args, kwargs = arq.enqueue_job.call_args
    assert args == (MODERATION_TASK_NAME, job.id)
    assert kwargs["_job_id"] == f"review-moderation:{job.id}:0"
    assert kwargs["_queue_name"] == "ai_queue"
    assert kwargs["_defer_by"] is None


async def test_skips_review_with_existing_job(sf, world) -> None:
    review_id = await _add_review(sf, world)
    async with sf() as db, db.begin():
        db.add(ReviewModerationJob(review_id=review_id, review_version=1, idempotency_key=f"review:{review_id}:v1", status="failed"))

    counts, arq = await _backfill(sf)
    assert counts["candidates"] == 0
    arq.enqueue_job.assert_not_called()
    assert len(await _jobs(sf, world)) == 1


async def test_skips_ineligible_reviews(sf, world) -> None:
    await _add_review(sf, world, deleted=True)
    await _add_review(sf, world, content="   \n")
    await _add_review(sf, world, content=None)
    for status in ("accepted", "collapsed", "needs_review", "not_required"):
        await _add_review(sf, world, status=status)

    counts, arq = await _backfill(sf)
    assert counts["candidates"] == 0
    arq.enqueue_job.assert_not_called()
    assert await _jobs(sf, world) == []


async def test_second_run_creates_nothing(sf, world) -> None:
    await _add_review(sf, world)
    await _add_review(sf, world)
    first, _ = await _backfill(sf)
    second, arq = await _backfill(sf)

    assert first["created"] == 2
    assert second == {"candidates": 0, "created": 0, "enqueued": 0, "enqueue_failed": 0}
    arq.enqueue_job.assert_not_called()
    assert len(await _jobs(sf, world)) == 2


async def test_dry_run_creates_nothing(sf, world) -> None:
    await _add_review(sf, world)
    counts, arq = await _backfill(sf, dry_run=True)

    assert counts == {"candidates": 1, "created": 0, "enqueued": 0, "enqueue_failed": 0}
    arq.enqueue_job.assert_not_called()
    assert await _jobs(sf, world) == []


async def test_limit_and_batches(sf, world) -> None:
    for _ in range(5):
        await _add_review(sf, world)
    counts, _ = await _backfill(sf, limit=3, batch_size=2)
    assert counts["created"] == 3
    assert len(await _jobs(sf, world)) == 3

    counts, _ = await _backfill(sf, batch_size=2)
    assert counts["created"] == 2
    assert len(await _jobs(sf, world)) == 5


async def test_spread_staggers_defer(sf, world) -> None:
    for _ in range(4):
        await _add_review(sf, world)
    _, arq = await _backfill(sf, spread_seconds=40, batch_size=3)

    defers = [c.kwargs["_defer_by"] for c in arq.enqueue_job.call_args_list]
    assert defers == [None, 10, 20, 30]


async def test_enqueue_failure_counted_and_row_stays_pending(sf, world) -> None:
    review_id = await _add_review(sf, world)
    arq = AsyncMock()
    arq.enqueue_job.side_effect = RuntimeError("redis down")
    counts, _ = await _backfill(sf, arq)

    assert counts == {"candidates": 1, "created": 1, "enqueued": 0, "enqueue_failed": 1}
    (job,) = await _jobs(sf, world)
    assert (job.status, job.enqueued_at) == ("pending", None)
    async with sf() as db:
        assert (await db.get(Review, review_id)).moderation_status == "pending"
    again, _ = await _backfill(sf)
    assert again["candidates"] == 0
