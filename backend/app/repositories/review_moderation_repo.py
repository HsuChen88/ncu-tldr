import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import sqlalchemy as sa
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.course import Course
from app.models.course_teacher import CourseTeacher
from app.models.credit_adjustment_suggestion import CreditAdjustmentSuggestion
from app.models.review import Review
from app.models.review_moderation_job import ReviewModerationJob
from app.models.teacher import Teacher

logger = logging.getLogger(__name__)


def moderation_idempotency_key(review_id: int, review_version: int) -> str:
    return f"review:{review_id}:v{review_version}"


class ReviewModerationRepository:
    async def get_job(self, db: AsyncSession, job_id: int) -> ReviewModerationJob | None:
        return await db.get(ReviewModerationJob, job_id)

    async def create_job_idempotent(self, db: AsyncSession, review_id: int, review_version: int, *, max_attempts: int) -> int:
        """Insert the job for ``(review_id, review_version)`` unless it already exists; return its id."""
        key = moderation_idempotency_key(review_id, review_version)
        stmt = (
            pg_insert(ReviewModerationJob)
            .values(review_id=review_id, review_version=review_version, idempotency_key=key, max_attempts=max_attempts)
            .on_conflict_do_nothing(index_elements=["idempotency_key"])
            .returning(ReviewModerationJob.id)
        )
        job_id = (await db.execute(stmt)).scalar_one_or_none()
        if job_id is None:
            job_id = (await db.execute(select(ReviewModerationJob.id).where(ReviewModerationJob.idempotency_key == key))).scalar_one()
        return job_id

    def _backfill_candidates(self):
        has_job = (
            select(ReviewModerationJob.id)
            .where(ReviewModerationJob.review_id == Review.id, ReviewModerationJob.review_version == Review.version)
            .exists()
        )
        return (
            Review.is_deleted.is_(False),
            Review.moderation_status == "pending",
            sa.func.btrim(sa.func.coalesce(Review.content, ""), " \t\r\n") != "",
            ~has_job,
        )

    async def count_backfill_candidates(self, db: AsyncSession, *, limit: int | None = None) -> int:
        """Reviews pending moderation that have no job row for their current version."""
        ids = select(Review.id).where(*self._backfill_candidates()).order_by(Review.id)
        if limit is not None:
            ids = ids.limit(limit)
        return (await db.execute(select(sa.func.count()).select_from(ids.subquery()))).scalar_one()

    async def list_backfill_candidates(self, db: AsyncSession, *, after_id: int, limit: int) -> list[tuple[int, int]]:
        """``(review_id, version)`` of candidates with id above ``after_id``, ordered by id."""
        result = await db.execute(
            select(Review.id, Review.version).where(Review.id > after_id, *self._backfill_candidates()).order_by(Review.id).limit(limit)
        )
        return [(row[0], row[1]) for row in result.all()]

    async def supersede_older_pending(self, db: AsyncSession, review_id: int, current_version: int) -> int:
        """Mark pending jobs for versions older than ``current_version`` as superseded."""
        now = datetime.now(UTC)
        result = await db.execute(
            update(ReviewModerationJob)
            .where(
                ReviewModerationJob.review_id == review_id,
                ReviewModerationJob.status == "pending",
                ReviewModerationJob.review_version < current_version,
            )
            .values(status="superseded", finished_at=now, updated_at=now)
        )
        return result.rowcount or 0

    async def mark_enqueued(self, db: AsyncSession, job_id: int) -> None:
        now = datetime.now(UTC)
        await db.execute(update(ReviewModerationJob).where(ReviewModerationJob.id == job_id).values(enqueued_at=now, updated_at=now))

    async def claim_job(self, db: AsyncSession, job_id: int) -> ReviewModerationJob | None:
        """Atomically move a due ``pending`` job to ``running``; None when nothing was claimed."""
        now = datetime.now(UTC)
        result = await db.execute(
            update(ReviewModerationJob)
            .where(
                ReviewModerationJob.id == job_id,
                ReviewModerationJob.status == "pending",
                sa.or_(ReviewModerationJob.next_attempt_at.is_(None), ReviewModerationJob.next_attempt_at <= now),
            )
            .values(status="running", attempts=ReviewModerationJob.attempts + 1, started_at=now, updated_at=now)
            .returning(ReviewModerationJob)
            .execution_options(populate_existing=True)
        )
        return result.scalar_one_or_none()

    async def lock_review(self, db: AsyncSession, review_id: int) -> Review | None:
        result = await db.execute(select(Review).where(Review.id == review_id).with_for_update().execution_options(populate_existing=True))
        return result.scalar_one_or_none()

    async def get_course_with_teacher_names(self, db: AsyncSession, course_id: int) -> tuple[Course | None, list[str]]:
        course = await db.get(Course, course_id)
        if course is None:
            return None, []
        result = await db.execute(
            select(Teacher.name)
            .join(CourseTeacher, CourseTeacher.teacher_id == Teacher.id)
            .where(CourseTeacher.course_id == course_id)
            .order_by(Teacher.name)
        )
        return course, list(result.scalars())

    async def set_input_hash(self, db: AsyncSession, job_id: int, input_hash: str) -> None:
        await db.execute(
            update(ReviewModerationJob).where(ReviewModerationJob.id == job_id).values(input_hash=input_hash, updated_at=datetime.now(UTC))
        )

    async def _finish_running(self, db: AsyncSession, job_id: int, **values: Any) -> bool:
        now = datetime.now(UTC)
        result = await db.execute(
            update(ReviewModerationJob)
            .where(ReviewModerationJob.id == job_id, ReviewModerationJob.status == "running")
            .values(updated_at=now, **values)
        )
        return bool(result.rowcount)

    async def mark_superseded(self, db: AsyncSession, job_id: int) -> bool:
        return await self._finish_running(db, job_id, status="superseded", finished_at=datetime.now(UTC))

    async def mark_succeeded(self, db: AsyncSession, job_id: int, **values: Any) -> bool:
        return await self._finish_running(db, job_id, status="succeeded", error_code=None, finished_at=datetime.now(UTC), **values)

    async def mark_failed(self, db: AsyncSession, job_id: int, error_code: str) -> bool:
        return await self._finish_running(db, job_id, status="failed", error_code=error_code, finished_at=datetime.now(UTC))

    async def mark_retry(self, db: AsyncSession, job_id: int, error_code: str, next_attempt_at: datetime) -> bool:
        return await self._finish_running(
            db, job_id, status="pending", error_code=error_code, next_attempt_at=next_attempt_at, enqueued_at=None
        )

    async def fail_review_if_current(self, db: AsyncSession, review_id: int, review_version: int, error_code: str) -> None:
        """Flag the review for manual review when its current version could not be moderated."""
        now = datetime.now(UTC)
        await db.execute(
            update(Review)
            .where(Review.id == review_id, Review.version == review_version, Review.is_deleted.is_(False))
            .values(
                moderation_status="needs_review",
                moderation_reasons=[f"moderation_failed:{error_code}"],
                moderated_version=review_version,
                moderated_at=now,
            )
        )

    async def insert_credit_suggestion(
        self, db: AsyncSession, *, user_id: Any, review_id: int, review_version: int, job_id: int, reason_codes: list[str]
    ) -> bool:
        """Insert a ``suggested`` row unless the review already has a live suggestion."""
        stmt = (
            pg_insert(CreditAdjustmentSuggestion)
            .values(user_id=user_id, review_id=review_id, review_version=review_version, job_id=job_id, reason_codes=reason_codes)
            .on_conflict_do_nothing(index_elements=["review_id"], index_where=sa.text("status IN ('suggested', 'confirmed')"))
            .returning(CreditAdjustmentSuggestion.id)
        )
        return (await db.execute(stmt)).scalar_one_or_none() is not None

    async def list_requeue_candidate_ids(self, db: AsyncSession, *, requeue_after_seconds: int, limit: int = 100) -> list[int]:
        """Pending jobs never enqueued (or enqueued long ago) whose next attempt is due."""
        now = datetime.now(UTC)
        result = await db.execute(
            select(ReviewModerationJob.id)
            .where(
                ReviewModerationJob.status == "pending",
                sa.or_(
                    ReviewModerationJob.enqueued_at.is_(None),
                    ReviewModerationJob.enqueued_at < now - timedelta(seconds=requeue_after_seconds),
                ),
                sa.or_(ReviewModerationJob.next_attempt_at.is_(None), ReviewModerationJob.next_attempt_at <= now),
            )
            .order_by(ReviewModerationJob.id)
            .limit(limit)
        )
        return list(result.scalars())

    async def list_stale_running(self, db: AsyncSession, *, stale_after_seconds: int, limit: int = 100) -> list[ReviewModerationJob]:
        cutoff = datetime.now(UTC) - timedelta(seconds=stale_after_seconds)
        result = await db.execute(
            select(ReviewModerationJob)
            .where(ReviewModerationJob.status == "running", ReviewModerationJob.started_at < cutoff)
            .order_by(ReviewModerationJob.id)
            .limit(limit)
        )
        return list(result.scalars())


review_moderation_repo = ReviewModerationRepository()
