import uuid
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.security import hash_password
from app.models.course import Course
from app.models.review import Review
from app.models.review_moderation_job import ReviewModerationJob
from app.models.user import User
from app.services.review_moderation_service import (
    MODERATION_TASK_NAME,
    enqueue_moderation_job,
    request_moderation,
)


@pytest_asyncio.fixture
async def course(db: AsyncSession) -> Course:
    course = Course(
        class_no=f"MOD-{uuid.uuid4()}",
        subject_code="MOD",
        section="A",
        teacher_key="",
        title="Synthetic course",
        credit=3,
        course_type="ELECTIVE",
    )
    db.add(course)
    await db.flush()
    return course


@pytest_asyncio.fixture
async def user(db: AsyncSession) -> User:
    user = User(
        email=f"{uuid.uuid4().hex[:8]}@cc.ncu.edu.tw",
        hashed_password=hash_password("pw"),
        display_name="moderation tester",
        email_verified=True,
    )
    db.add(user)
    await db.flush()
    return user


async def _review(db: AsyncSession, course: Course, user: User, content: str | None, *, version: int = 1) -> Review:
    review = Review(course_id=course.id, user_id=user.id, semester="114-1", content=content, version=version)
    db.add(review)
    await db.flush()
    return review


async def _jobs(db: AsyncSession, review_id: int) -> list[ReviewModerationJob]:
    result = await db.execute(
        select(ReviewModerationJob).where(ReviewModerationJob.review_id == review_id).order_by(ReviewModerationJob.review_version)
    )
    return list(result.scalars())


@pytest.mark.parametrize("content", [None, "", "   \n"])
async def test_blank_text_is_not_required_and_creates_no_job(db: AsyncSession, course: Course, user: User, content: str | None) -> None:
    review = await _review(db, course, user, content)

    job_id = await request_moderation(db, review, previous_status=None)

    assert job_id is None
    assert review.moderation_status == "not_required"
    assert review.moderation_reasons is None
    assert review.moderated_version == review.version
    assert review.moderated_at is not None
    assert await _jobs(db, review.id) == []


async def test_text_creates_pending_status_and_job(db: AsyncSession, course: Course, user: User) -> None:
    review = await _review(db, course, user, "Useful lectures")

    job_id = await request_moderation(db, review, previous_status=None)

    assert job_id is not None
    assert review.moderation_status == "pending"
    job = (await _jobs(db, review.id))[0]
    assert job.id == job_id
    assert job.review_version == 1
    assert job.status == "pending"
    assert job.attempts == 0
    assert job.max_attempts == get_settings().review_moderation_max_attempts
    assert job.idempotency_key == f"review:{review.id}:v1"
    assert job.enqueued_at is None


async def test_previous_collapsed_status_stays_collapsed(db: AsyncSession, course: Course, user: User) -> None:
    review = await _review(db, course, user, "Edited text", version=2)

    job_id = await request_moderation(db, review, previous_status="collapsed")

    assert job_id is not None
    assert review.moderation_status == "collapsed"


@pytest.mark.parametrize("previous", ["accepted", "needs_review", "pending", "not_required"])
async def test_other_previous_statuses_become_pending(db: AsyncSession, course: Course, user: User, previous: str) -> None:
    review = await _review(db, course, user, "Edited text", version=2)

    await request_moderation(db, review, previous_status=previous)

    assert review.moderation_status == "pending"


async def test_second_call_for_same_version_is_idempotent(db: AsyncSession, course: Course, user: User) -> None:
    review = await _review(db, course, user, "Useful lectures")

    first = await request_moderation(db, review, previous_status=None)
    second = await request_moderation(db, review, previous_status=None)

    assert first == second
    assert len(await _jobs(db, review.id)) == 1


async def test_new_version_supersedes_older_pending_job(db: AsyncSession, course: Course, user: User) -> None:
    review = await _review(db, course, user, "First text")
    first = await request_moderation(db, review, previous_status=None)

    review.version = 2
    review.content = "Second text"
    await db.flush()
    second = await request_moderation(db, review, previous_status="pending")

    assert second is not None and second != first
    jobs = await _jobs(db, review.id)
    assert [(j.review_version, j.status) for j in jobs] == [(1, "superseded"), (2, "pending")]
    assert jobs[0].finished_at is not None
    assert jobs[1].finished_at is None


async def test_blank_edit_supersedes_pending_job(db: AsyncSession, course: Course, user: User) -> None:
    review = await _review(db, course, user, "First text")
    await request_moderation(db, review, previous_status=None)

    review.version = 2
    review.content = None
    await db.flush()
    assert await request_moderation(db, review, previous_status="pending") is None

    assert [(j.review_version, j.status) for j in await _jobs(db, review.id)] == [(1, "superseded")]
    assert review.moderation_status == "not_required"


async def test_enqueue_success_marks_enqueued_and_calls_arq(db: AsyncSession, course: Course, user: User) -> None:
    review = await _review(db, course, user, "Useful lectures")
    job_id = await request_moderation(db, review, previous_status=None)
    assert job_id is not None
    arq = AsyncMock()

    assert await enqueue_moderation_job(db, arq, job_id, defer_seconds=30) is True

    arq.enqueue_job.assert_awaited_once_with(
        MODERATION_TASK_NAME,
        job_id,
        _job_id=f"review-moderation:{job_id}:0",
        _queue_name=get_settings().ai_arq_queue_name,
        _defer_by=30,
    )
    job = await db.get(ReviewModerationJob, job_id)
    await db.refresh(job)
    assert job.enqueued_at is not None
    assert job.status == "pending"


async def test_enqueue_without_defer_passes_none(db: AsyncSession, course: Course, user: User) -> None:
    review = await _review(db, course, user, "Useful lectures")
    job_id = await request_moderation(db, review, previous_status=None)
    assert job_id is not None
    arq = AsyncMock()

    assert await enqueue_moderation_job(db, arq, job_id) is True

    assert arq.enqueue_job.await_args.kwargs["_defer_by"] is None


async def test_enqueue_failure_returns_false_and_leaves_job_pending(db: AsyncSession, course: Course, user: User) -> None:
    review = await _review(db, course, user, "Useful lectures")
    job_id = await request_moderation(db, review, previous_status=None)
    assert job_id is not None
    # Persist the review/job as the request transaction would have, so a rollback cannot erase them.
    await db.commit()
    review_id, course_id, user_id = review.id, course.id, user.id
    arq = AsyncMock()
    arq.enqueue_job.side_effect = ConnectionError("redis down")

    assert await enqueue_moderation_job(db, arq, job_id) is False

    job = await db.get(ReviewModerationJob, job_id)
    await db.refresh(job)
    assert job.status == "pending"
    assert job.enqueued_at is None
    # Committed test rows: remove so later tests stay isolated.
    await db.delete(await db.get(Review, review_id))
    await db.delete(await db.get(Course, course_id))
    await db.delete(await db.get(User, user_id))
    await db.commit()
