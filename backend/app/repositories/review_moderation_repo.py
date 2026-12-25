import logging
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.review_moderation_job import ReviewModerationJob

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


review_moderation_repo = ReviewModerationRepository()
