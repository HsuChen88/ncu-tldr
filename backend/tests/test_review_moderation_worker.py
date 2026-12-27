import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.security import hash_password
from app.models.course import Course
from app.models.course_teacher import CourseTeacher
from app.models.credit_adjustment_suggestion import CreditAdjustmentSuggestion
from app.models.review import Review
from app.models.review_moderation_job import ReviewModerationJob
from app.models.teacher import Teacher
from app.models.user import User
from app.services.jev.client import get_jev_reviewer
from app.services.jev.errors import JevPermanentError, JevTransientError
from app.services.jev.types import Answer, JevInput, JevJudgments, JevResult, Judgment
from app.services.review_moderation_service import (
    MODERATION_TASK_NAME,
    compute_retry_delay_seconds,
    process_moderation_job,
    recover_moderation_jobs,
)


def _judgments(**overrides: tuple[Answer, float]) -> JevJudgments:
    base = {
        "comprehensible_substantive": (Answer.YES, 1.0),
        "course_related_info": (Answer.YES, 1.0),
        "emotion_only": (Answer.NO, 1.0),
        "irrelevant_or_ad": (Answer.NO, 1.0),
        "contradicts_same_semester": (Answer.UNKNOWN, 0.0),
    }
    base.update(overrides)
    return JevJudgments(**{k: Judgment(answer=a, confidence=c, reason="synthetic") for k, (a, c) in base.items()})


ACCEPT = _judgments()
COLLAPSE = _judgments(irrelevant_or_ad=(Answer.YES, 1.0))


class StubReviewer:
    def __init__(self, judgments: JevJudgments | None = None, error: Exception | None = None, before_return=None) -> None:
        self.judgments = judgments
        self.error = error
        self.before_return = before_return
        self.calls: list[JevInput] = []

    async def review(self, inp: JevInput) -> JevResult:
        self.calls.append(inp)
        if self.before_return is not None:
            await self.before_return()
        if self.error is not None:
            raise self.error
        assert self.judgments is not None
        return JevResult(judgments=self.judgments, model_version="stub/1", duration_ms=7)


@pytest.fixture
def sf(engine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest_asyncio.fixture
async def world(sf) -> AsyncIterator[SimpleNamespace]:
    async with sf() as db, db.begin():
        user = User(
            email=f"{uuid.uuid4().hex[:8]}@cc.ncu.edu.tw",
            hashed_password=hash_password("pw"),
            display_name="worker tester",
            email_verified=True,
        )
        teacher = Teacher(name=f"T-{uuid.uuid4().hex[:6]}")
        course = Course(
            class_no=f"MW-{uuid.uuid4()}",
            subject_code="MW",
            section="A",
            teacher_key="",
            title="Synthetic",
            credit=3,
            course_type="ELECTIVE",
        )
        db.add_all([user, teacher, course])
        await db.flush()
        db.add(CourseTeacher(course_id=course.id, teacher_id=teacher.id))
        review = Review(
            course_id=course.id, user_id=user.id, semester="114-1", content="Synthetic review text", moderation_status="pending"
        )
        db.add(review)
        await db.flush()
        job = ReviewModerationJob(review_id=review.id, review_version=1, idempotency_key=f"review:{review.id}:v1", max_attempts=3)
        db.add(job)
        await db.flush()
        ns = SimpleNamespace(user_id=user.id, course_id=course.id, review_id=review.id, job_id=job.id, teacher_id=teacher.id)
    yield ns
    async with sf() as db, db.begin():
        await db.execute(delete(Course).where(Course.id == ns.course_id))
        await db.execute(delete(Teacher).where(Teacher.id == ns.teacher_id))
        await db.execute(delete(User).where(User.id == ns.user_id))


async def _job(sf, job_id: int) -> ReviewModerationJob:
    async with sf() as db:
        return (await db.execute(select(ReviewModerationJob).where(ReviewModerationJob.id == job_id))).scalar_one()


async def _review(sf, review_id: int) -> Review:
    async with sf() as db:
        return (await db.execute(select(Review).where(Review.id == review_id))).scalar_one()


async def _suggestions(sf, review_id: int) -> list[CreditAdjustmentSuggestion]:
    async with sf() as db:
        result = await db.execute(select(CreditAdjustmentSuggestion).where(CreditAdjustmentSuggestion.review_id == review_id))
        return list(result.scalars())


async def _run(sf, world, reviewer, arq: AsyncMock | None = None, **kw) -> AsyncMock:
    arq = arq or AsyncMock()
    await process_moderation_job(sf, world.job_id, reviewer, arq, **kw)
    return arq


async def _set_job(sf, job_id: int, **values) -> None:
    async with sf() as db, db.begin():
        await db.execute(update(ReviewModerationJob).where(ReviewModerationJob.id == job_id).values(**values))


async def test_accepted_path(sf, world) -> None:
    reviewer = StubReviewer(ACCEPT)
    await _run(sf, world, reviewer)

    job = await _job(sf, world.job_id)
    assert (job.status, job.outcome, job.attempts) == ("succeeded", "accepted", 1)
    assert job.reasons == ["accepted"]
    assert job.model_version == "stub/1"
    assert job.question_set_version and job.rule_version and job.input_hash
    assert job.judgments["course_related_info"]["answer"] == "yes"
    assert job.duration_ms == 7 and job.finished_at is not None
    review = await _review(sf, world.review_id)
    assert (review.moderation_status, review.moderated_version, review.moderation_reasons) == ("accepted", 1, ["accepted"])
    assert review.moderated_at is not None
    assert await _suggestions(sf, world.review_id) == []
    assert reviewer.calls[0].course.teachers and "user" not in reviewer.calls[0].model_dump_json().lower()


async def test_collapsed_creates_exactly_one_suggestion(sf, world) -> None:
    await _run(sf, world, StubReviewer(COLLAPSE))

    review = await _review(sf, world.review_id)
    assert review.moderation_status == "collapsed"
    suggestions = await _suggestions(sf, world.review_id)
    assert len(suggestions) == 1
    assert suggestions[0].status == "suggested"
    assert suggestions[0].user_id == world.user_id
    assert suggestions[0].job_id == world.job_id
    assert suggestions[0].reason_codes == ["irrelevant_or_ad"]


async def test_collapsed_without_author_creates_no_suggestion(sf, world) -> None:
    async with sf() as db, db.begin():
        await db.execute(update(Review).where(Review.id == world.review_id).values(user_id=None))

    await _run(sf, world, StubReviewer(COLLAPSE))

    assert (await _review(sf, world.review_id)).moderation_status == "collapsed"
    assert await _suggestions(sf, world.review_id) == []


async def test_needs_review_creates_no_suggestion(sf, world) -> None:
    await _run(sf, world, get_jev_reviewer(SimpleNamespace(jev_provider="fake", jev_fake_mode="uncertain")))

    assert (await _review(sf, world.review_id)).moderation_status == "needs_review"
    assert await _suggestions(sf, world.review_id) == []


async def test_duplicate_delivery_is_noop(sf, world) -> None:
    reviewer = StubReviewer(COLLAPSE)
    await _run(sf, world, reviewer)
    await _run(sf, world, reviewer)

    assert len(reviewer.calls) == 1
    assert (await _job(sf, world.job_id)).attempts == 1
    assert len(await _suggestions(sf, world.review_id)) == 1


@pytest.mark.parametrize("live_status", ["suggested", "confirmed"])
async def test_rereview_collapse_with_live_suggestion_creates_no_new_one(sf, world, live_status: str) -> None:
    await _run(sf, world, StubReviewer(COLLAPSE))
    async with sf() as db, db.begin():
        await db.execute(
            update(CreditAdjustmentSuggestion).where(CreditAdjustmentSuggestion.review_id == world.review_id).values(status=live_status)
        )
        await db.execute(update(Review).where(Review.id == world.review_id).values(version=2, moderation_status="collapsed"))
        job2 = ReviewModerationJob(review_id=world.review_id, review_version=2, idempotency_key=f"review:{world.review_id}:v2")
        db.add(job2)
        await db.flush()
        job2_id = job2.id

    await process_moderation_job(sf, job2_id, StubReviewer(COLLAPSE), AsyncMock())

    assert (await _job(sf, job2_id)).status == "succeeded"
    suggestions = await _suggestions(sf, world.review_id)
    assert [s.status for s in suggestions] == [live_status]


async def test_collapsed_review_re_expands_when_accepted(sf, world) -> None:
    await _run(sf, world, StubReviewer(COLLAPSE))
    async with sf() as db, db.begin():
        await db.execute(update(Review).where(Review.id == world.review_id).values(version=2))
        job2 = ReviewModerationJob(review_id=world.review_id, review_version=2, idempotency_key=f"review:{world.review_id}:v2")
        db.add(job2)
        await db.flush()
        job2_id = job2.id

    await process_moderation_job(sf, job2_id, StubReviewer(ACCEPT), AsyncMock())

    review = await _review(sf, world.review_id)
    assert (review.moderation_status, review.moderated_version) == ("accepted", 2)


async def test_edit_between_claim_and_apply_supersedes_job(sf, world) -> None:
    async def bump() -> None:
        async with sf() as db, db.begin():
            await db.execute(update(Review).where(Review.id == world.review_id).values(version=2, moderation_status="pending"))

    await _run(sf, world, StubReviewer(COLLAPSE, before_return=bump))

    assert (await _job(sf, world.job_id)).status == "superseded"
    review = await _review(sf, world.review_id)
    assert (review.moderation_status, review.moderated_version) == ("pending", None)
    assert await _suggestions(sf, world.review_id) == []


async def test_stale_version_before_provider_call_skips_provider(sf, world) -> None:
    async with sf() as db, db.begin():
        await db.execute(update(Review).where(Review.id == world.review_id).values(version=2))
    reviewer = StubReviewer(ACCEPT)

    await _run(sf, world, reviewer)

    assert reviewer.calls == []
    assert (await _job(sf, world.job_id)).status == "superseded"


async def test_deleted_review_supersedes_job(sf, world) -> None:
    async with sf() as db, db.begin():
        await db.execute(update(Review).where(Review.id == world.review_id).values(is_deleted=True))
    reviewer = StubReviewer(ACCEPT)

    await _run(sf, world, reviewer)

    assert reviewer.calls == []
    assert (await _job(sf, world.job_id)).status == "superseded"
    assert (await _review(sf, world.review_id)).moderation_status == "pending"


async def test_transient_error_schedules_retry(sf, world) -> None:
    arq = await _run(sf, world, StubReviewer(error=JevTransientError("jev_timeout")), rand=lambda: 0.5)

    job = await _job(sf, world.job_id)
    assert (job.status, job.attempts, job.error_code) == ("pending", 1, "jev_timeout")
    assert job.next_attempt_at is not None and job.next_attempt_at > datetime.now(UTC)
    assert job.enqueued_at is not None
    arq.enqueue_job.assert_awaited_once()
    assert arq.enqueue_job.await_args.args == (MODERATION_TASK_NAME, world.job_id)
    assert arq.enqueue_job.await_args.kwargs["_defer_by"] == timedelta(seconds=30)
    assert (await _review(sf, world.review_id)).moderation_status == "pending"


async def test_retry_not_claimable_until_due(sf, world) -> None:
    await _run(sf, world, StubReviewer(error=JevTransientError("jev_rate_limited")))
    reviewer = StubReviewer(ACCEPT)

    await _run(sf, world, reviewer)
    assert reviewer.calls == []

    await _set_job(sf, world.job_id, next_attempt_at=datetime.now(UTC) - timedelta(seconds=1))
    await _run(sf, world, reviewer)
    job = await _job(sf, world.job_id)
    assert (job.status, job.attempts) == ("succeeded", 2)


async def test_unexpected_error_is_transient(sf, world) -> None:
    await _run(sf, world, StubReviewer(error=RuntimeError("secret provider text")))

    job = await _job(sf, world.job_id)
    assert (job.status, job.error_code) == ("pending", "unexpected_error")


async def test_exhausted_attempts_fail_and_flag_review(sf, world) -> None:
    await _set_job(sf, world.job_id, attempts=2)
    arq = await _run(sf, world, StubReviewer(error=JevTransientError("jev_provider_5xx")))

    job = await _job(sf, world.job_id)
    assert (job.status, job.attempts, job.error_code) == ("failed", 3, "jev_provider_5xx")
    arq.enqueue_job.assert_not_awaited()
    review = await _review(sf, world.review_id)
    assert (review.moderation_status, review.moderation_reasons) == ("needs_review", ["moderation_failed:jev_provider_5xx"])
    assert await _suggestions(sf, world.review_id) == []


async def test_permanent_error_fails_immediately(sf, world) -> None:
    arq = await _run(sf, world, StubReviewer(error=JevPermanentError("jev_content_policy")))

    job = await _job(sf, world.job_id)
    assert (job.status, job.attempts, job.error_code) == ("failed", 1, "jev_content_policy")
    arq.enqueue_job.assert_not_awaited()
    review = await _review(sf, world.review_id)
    assert (review.moderation_status, review.moderation_reasons) == ("needs_review", ["moderation_failed:jev_content_policy"])


async def test_failed_stale_job_does_not_touch_newer_review_version(sf, world) -> None:
    async def bump() -> None:
        async with sf() as db, db.begin():
            await db.execute(update(Review).where(Review.id == world.review_id).values(version=2))

    await _run(sf, world, StubReviewer(error=JevPermanentError("jev_content_policy"), before_return=bump))

    assert (await _job(sf, world.job_id)).status == "failed"
    assert (await _review(sf, world.review_id)).moderation_status == "pending"


def test_backoff_is_exponential_capped_and_jittered() -> None:
    kw = {"base": 30, "cap": 900}
    assert compute_retry_delay_seconds(1, rand=lambda: 0.5, **kw) == 30
    assert compute_retry_delay_seconds(2, rand=lambda: 0.5, **kw) == 60
    assert compute_retry_delay_seconds(2, rand=lambda: 0.0, **kw) == 30
    assert compute_retry_delay_seconds(2, rand=lambda: 1.0, **kw) == 90
    assert compute_retry_delay_seconds(20, rand=lambda: 0.5, **kw) == 900


async def test_recovery_requeues_unqueued_pending(sf, world) -> None:
    arq = AsyncMock()

    stats = await recover_moderation_jobs(sf, arq)

    assert stats["requeued"] >= 1
    # Other tests may leave committed pending jobs behind, so do not rely on call order.
    assert any(c.args[:2] == (MODERATION_TASK_NAME, world.job_id) for c in arq.enqueue_job.await_args_list)
    assert (await _job(sf, world.job_id)).enqueued_at is not None
    # Freshly enqueued: a second pass leaves it alone.
    arq2 = AsyncMock()
    await recover_moderation_jobs(sf, arq2)
    assert all(c.args[1] != world.job_id for c in arq2.enqueue_job.await_args_list)


async def test_recovery_requeues_old_enqueue_but_skips_not_yet_due(sf, world) -> None:
    await _set_job(sf, world.job_id, enqueued_at=datetime.now(UTC) - timedelta(hours=1))
    arq = AsyncMock()
    await recover_moderation_jobs(sf, arq)
    assert any(c.args[1] == world.job_id for c in arq.enqueue_job.await_args_list)

    await _set_job(
        sf, world.job_id, enqueued_at=datetime.now(UTC) - timedelta(hours=1), next_attempt_at=datetime.now(UTC) + timedelta(hours=1)
    )
    arq = AsyncMock()
    await recover_moderation_jobs(sf, arq)
    assert all(c.args[1] != world.job_id for c in arq.enqueue_job.await_args_list)


async def test_recovery_resets_stale_running_job(sf, world) -> None:
    await _set_job(sf, world.job_id, status="running", attempts=1, started_at=datetime.now(UTC) - timedelta(hours=1))
    arq = AsyncMock()

    await recover_moderation_jobs(sf, arq)

    job = await _job(sf, world.job_id)
    assert (job.status, job.error_code) == ("pending", "stale_timeout")
    assert any(c.args[1] == world.job_id for c in arq.enqueue_job.await_args_list)


async def test_recovery_ignores_fresh_running_job(sf, world) -> None:
    await _set_job(sf, world.job_id, status="running", attempts=1, started_at=datetime.now(UTC), enqueued_at=datetime.now(UTC))

    await recover_moderation_jobs(sf, AsyncMock())

    assert (await _job(sf, world.job_id)).status == "running"


async def test_recovery_fails_exhausted_stale_job(sf, world) -> None:
    await _set_job(sf, world.job_id, status="running", attempts=3, started_at=datetime.now(UTC) - timedelta(hours=1))
    arq = AsyncMock()

    await recover_moderation_jobs(sf, arq)

    job = await _job(sf, world.job_id)
    assert (job.status, job.error_code) == ("failed", "stale_timeout")
    assert all(c.args[1] != world.job_id for c in arq.enqueue_job.await_args_list)
    review = await _review(sf, world.review_id)
    assert (review.moderation_status, review.moderation_reasons) == ("needs_review", ["moderation_failed:stale_timeout"])
