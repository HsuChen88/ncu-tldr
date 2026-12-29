import logging
import random
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from arq import ArqRedis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import get_settings
from app.models.review import Review
from app.repositories.review_moderation_repo import review_moderation_repo
from app.services.jev.client import JevReviewer
from app.services.jev.errors import JevPermanentError, JevTransientError
from app.services.jev.input_builder import build_jev_input
from app.services.jev.rules import RULE_VERSION, decide
from app.services.jev.types import JevInput, JevResult, compute_input_hash
from app.services.review_points_service import reconcile_review_points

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


def compute_retry_delay_seconds(attempts: int, *, base: int, cap: int, rand: Callable[[], float] = random.random) -> float:
    """Exponential backoff after ``attempts`` failed tries, with 0.5x..1.5x jitter."""
    delay = min(cap, base * 2 ** max(attempts - 1, 0))
    return delay * (0.5 + rand())


async def _enqueue_attempt(
    arq: ArqRedis, session_factory: async_sessionmaker[AsyncSession], job_id: int, attempt_no: int, defer_seconds: float
) -> bool:
    """Enqueue the job id for its next attempt. Never raises; failure leaves recoverable pending."""
    try:
        await arq.enqueue_job(
            MODERATION_TASK_NAME,
            job_id,
            _job_id=f"review-moderation:{job_id}:{attempt_no}",
            _queue_name=get_settings().ai_arq_queue_name,
            _defer_by=timedelta(seconds=defer_seconds) if defer_seconds else None,
        )
        async with session_factory() as db, db.begin():
            await review_moderation_repo.mark_enqueued(db, job_id)
        return True
    except Exception as exc:
        logger.warning("Moderation re-enqueue failed job_id=%s error=%s", job_id, type(exc).__name__)
        return False


async def _fail_or_retry(
    session_factory: async_sessionmaker[AsyncSession],
    arq: ArqRedis,
    job_id: int,
    code: str,
    *,
    transient: bool,
    rand: Callable[[], float],
) -> None:
    """Steps 5-6: schedule a retry for a transient error, else fail the job terminally."""
    settings = get_settings()
    retry_at_delay: float | None = None
    attempts = 0
    async with session_factory() as db, db.begin():
        job = await review_moderation_repo.get_job(db, job_id)
        if job is None or job.status != "running":
            return
        attempts = job.attempts
        # Lock order everywhere: review row, then job row.
        await review_moderation_repo.lock_review(db, job.review_id)
        if transient and job.attempts < job.max_attempts:
            retry_at_delay = compute_retry_delay_seconds(
                job.attempts,
                base=settings.review_moderation_retry_base_seconds,
                cap=settings.review_moderation_retry_max_seconds,
                rand=rand,
            )
            await review_moderation_repo.mark_retry(db, job_id, code, datetime.now(UTC) + timedelta(seconds=retry_at_delay))
        else:
            await review_moderation_repo.mark_failed(db, job_id, code)
            await review_moderation_repo.fail_review_if_current(db, job.review_id, job.review_version, code)
    if retry_at_delay is None:
        logger.warning("Moderation job failed job_id=%s error_code=%s", job_id, code)
        return
    logger.info("Moderation job will retry job_id=%s attempt=%s error_code=%s", job_id, attempts, code)
    # attempts+1 keeps the arq job id distinct from the still-live id of the current run.
    await _enqueue_attempt(arq, session_factory, job_id, attempts + 1, retry_at_delay)


async def _prepare_input(
    session_factory: async_sessionmaker[AsyncSession], job_id: int, review_id: int, review_version: int
) -> JevInput | None:
    """Step 2-3 (read side). Returns None when the job was superseded."""
    async with session_factory() as db, db.begin():
        review = await db.get(Review, review_id, populate_existing=True)
        if review is None or review.is_deleted or review.version != review_version:
            await review_moderation_repo.mark_superseded(db, job_id)
            return None
        course, teacher_names = await review_moderation_repo.get_course_with_teacher_names(db, review.course_id)
        if course is None:
            await review_moderation_repo.mark_superseded(db, job_id)
            return None
        inp = build_jev_input(review, course, teacher_names)
        await review_moderation_repo.set_input_hash(db, job_id, compute_input_hash(inp))
        return inp


async def _apply_result(
    session_factory: async_sessionmaker[AsyncSession], job_id: int, review_id: int, review_version: int, inp: JevInput, result: JevResult
) -> None:
    """Step 4: write the decision in one transaction under a row lock on the review."""
    threshold = get_settings().review_moderation_confidence_threshold
    async with session_factory() as db, db.begin():
        review = await review_moderation_repo.lock_review(db, review_id)
        job = await review_moderation_repo.get_job(db, job_id)
        if job is None or job.status != "running":
            return
        if review is None or review.is_deleted or review.version != review_version:
            await review_moderation_repo.mark_superseded(db, job_id)
            return
        disposition = decide(result.judgments, threshold)
        now = datetime.now(UTC)
        await review_moderation_repo.mark_succeeded(
            db,
            job_id,
            input_hash=compute_input_hash(inp),
            judgments=result.judgments.model_dump(mode="json"),
            outcome=disposition.outcome.value,
            reasons=disposition.reasons,
            model_version=result.model_version,
            question_set_version=inp.question_set_version,
            rule_version=RULE_VERSION,
            prompt_tokens=result.usage.prompt_tokens,
            completion_tokens=result.usage.completion_tokens,
            estimated_cost_usd=result.usage.estimated_cost_usd,
            duration_ms=result.duration_ms,
        )
        review.moderation_status = disposition.outcome.value
        review.moderation_reasons = disposition.reasons
        review.moderated_version = review_version
        review.moderated_at = now
        await reconcile_review_points(db, review)
        if disposition.suggest_credit_penalty and review.user_id is not None:
            await review_moderation_repo.insert_credit_suggestion(
                db,
                user_id=review.user_id,
                review_id=review_id,
                review_version=review_version,
                job_id=job_id,
                reason_codes=disposition.reasons,
            )


async def process_moderation_job(
    session_factory: async_sessionmaker[AsyncSession],
    job_id: int,
    reviewer: JevReviewer,
    arq: ArqRedis,
    *,
    rand: Callable[[], float] = random.random,
) -> None:
    """Claim, review and apply one moderation job. Safe to deliver more than once.

    Short transactions only: the claim is committed before the provider call and no
    transaction is open while it runs.
    """
    async with session_factory() as db, db.begin():
        claimed = await review_moderation_repo.claim_job(db, job_id)
        if claimed is None:
            logger.info("Moderation job not claimable job_id=%s", job_id)
            return
        review_id, review_version = claimed.review_id, claimed.review_version

    try:
        inp = await _prepare_input(session_factory, job_id, review_id, review_version)
        if inp is None:
            logger.info("Moderation job superseded job_id=%s", job_id)
            return
        result = await reviewer.review(inp)
        await _apply_result(session_factory, job_id, review_id, review_version, inp, result)
    except JevPermanentError as exc:
        await _fail_or_retry(session_factory, arq, job_id, exc.code, transient=False, rand=rand)
    except JevTransientError as exc:
        await _fail_or_retry(session_factory, arq, job_id, exc.code, transient=True, rand=rand)
    except Exception as exc:
        logger.warning("Unexpected moderation error job_id=%s error=%s", job_id, type(exc).__name__)
        await _fail_or_retry(session_factory, arq, job_id, "unexpected_error", transient=True, rand=rand)
    else:
        logger.info("Moderation job done job_id=%s", job_id)


async def recover_moderation_jobs(session_factory: async_sessionmaker[AsyncSession], arq: ArqRedis) -> dict[str, int]:
    """Reset stale running jobs and re-enqueue unqueued/overdue pending jobs."""
    settings = get_settings()
    reset = failed = 0

    async with session_factory() as db:
        stale = await review_moderation_repo.list_stale_running(db, stale_after_seconds=settings.review_moderation_stale_after_seconds)
    for stale_job in stale:
        async with session_factory() as db, db.begin():
            job = await review_moderation_repo.get_job(db, stale_job.id)
            if job is None or job.status != "running":
                continue
            await review_moderation_repo.lock_review(db, job.review_id)
            if job.attempts < job.max_attempts:
                await review_moderation_repo.mark_retry(db, job.id, "stale_timeout", datetime.now(UTC))
                reset += 1
            else:
                await review_moderation_repo.mark_failed(db, job.id, "stale_timeout")
                await review_moderation_repo.fail_review_if_current(db, job.review_id, job.review_version, "stale_timeout")
                failed += 1

    async with session_factory() as db:
        ids = await review_moderation_repo.list_requeue_candidate_ids(
            db, requeue_after_seconds=settings.review_moderation_requeue_after_seconds
        )
    requeued = 0
    for job_id in ids:
        async with session_factory() as db:
            if await enqueue_moderation_job(db, arq, job_id):
                requeued += 1
    logger.info("Moderation recovery reset=%s failed=%s requeued=%s", reset, failed, requeued)
    return {"reset": reset, "failed": failed, "requeued": requeued}


async def backfill_moderation_jobs(
    session_factory: async_sessionmaker[AsyncSession],
    arq: ArqRedis,
    *,
    limit: int | None = None,
    batch_size: int = 50,
    spread_seconds: int = 0,
    dry_run: bool = False,
) -> dict[str, int]:
    """Create and enqueue jobs for pending reviews that never got one (see migration v39).

    Review status is left untouched. Safe to rerun: the idempotency key prevents duplicates and
    reviews that already have a job for their version are not selected. Enqueue failures are
    counted; recovery re-enqueues those rows later.
    """
    settings = get_settings()
    batch_size = max(batch_size, 1)
    async with session_factory() as db:
        candidates = await review_moderation_repo.count_backfill_candidates(db, limit=limit)
    counts = {"candidates": candidates, "created": 0, "enqueued": 0, "enqueue_failed": 0}
    if dry_run or candidates == 0:
        return counts

    after_id = 0
    processed = 0
    while processed < candidates:
        async with session_factory() as db, db.begin():
            batch = await review_moderation_repo.list_backfill_candidates(
                db, after_id=after_id, limit=min(batch_size, candidates - processed)
            )
            job_ids = [
                await review_moderation_repo.create_job_idempotent(
                    db, review_id, version, max_attempts=settings.review_moderation_max_attempts
                )
                for review_id, version in batch
            ]
        if not batch:
            break
        counts["created"] += len(job_ids)
        for job_id in job_ids:
            defer = processed * spread_seconds // candidates if spread_seconds > 0 else 0
            async with session_factory() as db:
                ok = await enqueue_moderation_job(db, arq, job_id, defer_seconds=defer)
            counts["enqueued" if ok else "enqueue_failed"] += 1
            processed += 1
        after_id = batch[-1][0]
    return counts
