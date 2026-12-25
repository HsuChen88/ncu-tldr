import logging
from datetime import UTC, datetime

from arq import ArqRedis
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.review import Review
from app.repositories.review_moderation_repo import review_moderation_repo

logger = logging.getLogger(__name__)

MODERATION_TASK_NAME = "moderate_review_task"


async def request_moderation(db: AsyncSession, review: Review, *, previous_status: str | None) -> int | None:
    """Set the review's moderation status for its current version and create the job.

    Runs inside the caller's request transaction, after the review row is flushed with its
    final ``version``. Does not commit. Returns the job id, or None when no job is needed.
    """
    settings = get_settings()
    await review_moderation_repo.supersede_older_pending(db, review.id, review.version)

    if not (review.content or "").strip():
        review.moderation_status = "not_required"
        review.moderation_reasons = None
        review.moderated_version = review.version
        review.moderated_at = datetime.now(UTC)
        await db.flush()
        return None

    # A collapsed review stays collapsed while the new version is re-reviewed.
    review.moderation_status = "collapsed" if previous_status == "collapsed" else "pending"
    await db.flush()
    return await review_moderation_repo.create_job_idempotent(
        db, review.id, review.version, max_attempts=settings.review_moderation_max_attempts
    )


async def enqueue_moderation_job(db: AsyncSession, arq: ArqRedis, job_id: int, *, defer_seconds: int = 0) -> bool:
    """Hand the job id to Redis. Call only after the request transaction committed.

    Never raises: on failure the row stays ``pending`` with ``enqueued_at`` NULL so recovery
    can re-enqueue it.
    """
    try:
        job = await review_moderation_repo.get_job(db, job_id)
        if job is None:
            logger.warning("Moderation job not found job_id=%s", job_id)
            return False
        await arq.enqueue_job(
            MODERATION_TASK_NAME,
            job_id,
            _job_id=f"review-moderation:{job_id}:{job.attempts}",
            _queue_name=get_settings().ai_arq_queue_name,
            _defer_by=defer_seconds or None,
        )
        await review_moderation_repo.mark_enqueued(db, job_id)
        await db.commit()
        return True
    except Exception as exc:
        logger.warning("Moderation enqueue failed job_id=%s error=%s", job_id, type(exc).__name__)
        try:
            await db.rollback()
        except Exception:
            logger.warning("Rollback after moderation enqueue failure also failed job_id=%s", job_id)
        return False
