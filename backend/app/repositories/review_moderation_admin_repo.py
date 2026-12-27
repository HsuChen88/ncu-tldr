import logging
import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.course import Course
from app.models.credit_adjustment_suggestion import CreditAdjustmentSuggestion
from app.models.review import Review
from app.models.review_moderation_action import ReviewModerationAction
from app.models.review_moderation_job import ReviewModerationJob
from app.models.user import User

logger = logging.getLogger(__name__)


TAIPEI_TZ = "Asia/Taipei"

ReviewRow = tuple[Review, str, str | None]
SuggestionRow = tuple[CreditAdjustmentSuggestion, str | None, int, str, str | None]


def _suggestion_select():
    """Suggestion joined with author name and the review's course/content, so lists need no extra queries."""
    return (
        select(CreditAdjustmentSuggestion, User.display_name, Review.course_id, Course.title, Review.content)
        .join(Review, Review.id == CreditAdjustmentSuggestion.review_id)
        .join(Course, Course.id == Review.course_id)
        .outerjoin(User, User.id == CreditAdjustmentSuggestion.user_id)
    )


class ReviewModerationAdminRepository:
    async def list_reviews(
        self, db: AsyncSession, *, status: str, course_id: int | None, limit: int, offset: int
    ) -> tuple[list[ReviewRow], int]:
        live = [Review.is_deleted.is_(False), Review.moderation_status == status]
        if course_id is not None:
            live.append(Review.course_id == course_id)
        total = (await db.execute(select(func.count(Review.id)).where(*live))).scalar_one()
        result = await db.execute(
            select(Review, Course.title, User.display_name)
            .join(Course, Course.id == Review.course_id)
            .outerjoin(User, User.id == Review.user_id)
            .where(*live)
            .order_by(Review.updated_at.desc(), Review.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return [(r, t, n) for r, t, n in result.all()], total

    async def review_row(self, db: AsyncSession, review_id: int) -> ReviewRow | None:
        """A review (deleted or not) with its course title and author name."""
        result = await db.execute(
            select(Review, Course.title, User.display_name)
            .join(Course, Course.id == Review.course_id)
            .outerjoin(User, User.id == Review.user_id)
            .where(Review.id == review_id)
        )
        row = result.first()
        return (row[0], row[1], row[2]) if row else None

    async def latest_jobs(self, db: AsyncSession, review_ids: list[int]) -> dict[int, ReviewModerationJob]:
        if not review_ids:
            return {}
        latest = (
            select(func.max(ReviewModerationJob.id))
            .where(ReviewModerationJob.review_id.in_(review_ids))
            .group_by(ReviewModerationJob.review_id)
        )
        result = await db.execute(select(ReviewModerationJob).where(ReviewModerationJob.id.in_(latest)))
        return {job.review_id: job for job in result.scalars().all()}

    async def get_review_for_update(self, db: AsyncSession, review_id: int) -> Review | None:
        result = await db.execute(select(Review).where(Review.id == review_id, Review.is_deleted.is_(False)).with_for_update())
        return result.scalar_one_or_none()

    async def add_action(
        self,
        db: AsyncSession,
        *,
        review_id: int,
        review_version: int,
        job_id: int | None,
        actor_user_id: uuid.UUID,
        from_status: str,
        to_status: str,
        note: str | None,
    ) -> ReviewModerationAction:
        action = ReviewModerationAction(
            review_id=review_id,
            review_version=review_version,
            job_id=job_id,
            actor_user_id=actor_user_id,
            from_status=from_status,
            to_status=to_status,
            note=note,
        )
        db.add(action)
        await db.flush()
        return action

    async def list_suggestions(self, db: AsyncSession, *, status: str, limit: int, offset: int) -> tuple[list[SuggestionRow], int]:
        cond = CreditAdjustmentSuggestion.status == status
        total = (await db.execute(select(func.count(CreditAdjustmentSuggestion.id)).where(cond))).scalar_one()
        result = await db.execute(
            _suggestion_select()
            .where(cond)
            .order_by(CreditAdjustmentSuggestion.created_at.desc(), CreditAdjustmentSuggestion.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return [tuple(row) for row in result.all()], total

    async def suggestion_row(self, db: AsyncSession, suggestion_id: int) -> SuggestionRow | None:
        result = await db.execute(_suggestion_select().where(CreditAdjustmentSuggestion.id == suggestion_id))
        row = result.first()
        return tuple(row) if row else None

    async def suggestions_for_review(self, db: AsyncSession, review_id: int) -> list[SuggestionRow]:
        result = await db.execute(
            _suggestion_select()
            .where(CreditAdjustmentSuggestion.review_id == review_id)
            .order_by(CreditAdjustmentSuggestion.created_at.desc(), CreditAdjustmentSuggestion.id.desc())
        )
        return [tuple(row) for row in result.all()]

    async def jobs_for_review(self, db: AsyncSession, review_id: int) -> list[ReviewModerationJob]:
        result = await db.execute(
            select(ReviewModerationJob).where(ReviewModerationJob.review_id == review_id).order_by(ReviewModerationJob.id.desc())
        )
        return list(result.scalars().all())

    async def actions_for_review(self, db: AsyncSession, review_id: int) -> list[tuple[ReviewModerationAction, str | None]]:
        result = await db.execute(
            select(ReviewModerationAction, User.display_name)
            .outerjoin(User, User.id == ReviewModerationAction.actor_user_id)
            .where(ReviewModerationAction.review_id == review_id)
            .order_by(ReviewModerationAction.created_at.desc(), ReviewModerationAction.id.desc())
        )
        return [(a, n) for a, n in result.all()]

    # ---- stats: every method below is a single aggregate query ----

    async def review_status_counts(self, db: AsyncSession) -> dict[str, int]:
        result = await db.execute(
            select(Review.moderation_status, func.count(Review.id)).where(Review.is_deleted.is_(False)).group_by(Review.moderation_status)
        )
        return dict(result.all())

    async def job_status_counts(self, db: AsyncSession) -> dict[str, int]:
        result = await db.execute(
            select(ReviewModerationJob.status, func.count(ReviewModerationJob.id)).group_by(ReviewModerationJob.status)
        )
        return dict(result.all())

    async def suggestion_status_counts(self, db: AsyncSession) -> dict[str, int]:
        result = await db.execute(
            select(CreditAdjustmentSuggestion.status, func.count(CreditAdjustmentSuggestion.id)).group_by(CreditAdjustmentSuggestion.status)
        )
        return dict(result.all())

    async def window_summary(self, db: AsyncSession, since: datetime):
        job = ReviewModerationJob
        result = await db.execute(
            select(
                func.count(job.id),
                func.count(job.id).filter(job.status == "succeeded"),
                func.count(job.id).filter(job.status == "failed"),
                func.count(job.id).filter(job.attempts > 1),
                func.avg(job.duration_ms).filter(job.status == "succeeded"),
                func.coalesce(func.sum(job.prompt_tokens), 0),
                func.coalesce(func.sum(job.completion_tokens), 0),
                func.coalesce(func.sum(job.estimated_cost_usd), 0),
            ).where(job.finished_at >= since)
        )
        return result.one()

    async def manual_decisions_since(self, db: AsyncSession, since: datetime) -> int:
        return (
            await db.execute(select(func.count(ReviewModerationAction.id)).where(ReviewModerationAction.created_at >= since))
        ).scalar_one()

    async def totals(self, db: AsyncSession):
        job = ReviewModerationJob
        result = await db.execute(
            select(
                func.count(job.id).filter(job.finished_at.is_not(None)),
                func.coalesce(func.sum(job.prompt_tokens), 0),
                func.coalesce(func.sum(job.estimated_cost_usd), 0),
            )
        )
        return result.one()

    async def daily_buckets(self, db: AsyncSession, since: datetime):
        job = ReviewModerationJob
        day = sa.cast(func.timezone(TAIPEI_TZ, job.finished_at), sa.Date)
        result = await db.execute(
            select(
                day.label("day"),
                func.count(job.id).filter(job.outcome == "accepted"),
                func.count(job.id).filter(job.outcome == "collapsed"),
                func.count(job.id).filter(job.outcome == "needs_review"),
                func.count(job.id).filter(job.status == "failed"),
                func.coalesce(func.sum(job.estimated_cost_usd), 0),
            )
            .where(job.finished_at >= since)
            .group_by(day)
        )
        return {row[0]: row[1:] for row in result.all()}

    async def error_codes(self, db: AsyncSession, since: datetime) -> list[tuple[str, int]]:
        job = ReviewModerationJob
        count = func.count(job.id)
        result = await db.execute(
            select(job.error_code, count)
            .where(job.finished_at >= since, job.error_code.is_not(None))
            .group_by(job.error_code)
            .order_by(count.desc(), job.error_code)
        )
        return [(c, n) for c, n in result.all()]

    async def versions(self, db: AsyncSession, since: datetime):
        job = ReviewModerationJob
        count = func.count(job.id)
        result = await db.execute(
            select(job.model_version, job.rule_version, job.question_set_version, count)
            .where(job.finished_at >= since, job.status == "succeeded")
            .group_by(job.model_version, job.rule_version, job.question_set_version)
            .order_by(count.desc(), job.model_version, job.rule_version, job.question_set_version)
        )
        return result.all()

    async def get_suggestion_for_update(self, db: AsyncSession, suggestion_id: int) -> CreditAdjustmentSuggestion | None:
        result = await db.execute(
            select(CreditAdjustmentSuggestion).where(CreditAdjustmentSuggestion.id == suggestion_id).with_for_update()
        )
        return result.scalar_one_or_none()

    async def live_suggestions_for_review_for_update(self, db: AsyncSession, review_id: int) -> list[CreditAdjustmentSuggestion]:
        """Lock the review's ``suggested``/``confirmed`` suggestions; settled ones are not returned."""
        result = await db.execute(
            select(CreditAdjustmentSuggestion)
            .where(CreditAdjustmentSuggestion.review_id == review_id, CreditAdjustmentSuggestion.status.in_(("suggested", "confirmed")))
            .order_by(CreditAdjustmentSuggestion.id)
            .with_for_update()
        )
        return list(result.scalars().all())

    async def user_exists(self, db: AsyncSession, user_id: uuid.UUID) -> bool:
        return (await db.execute(select(User.id).where(User.id == user_id))).first() is not None

    async def credit_counts(self, db: AsyncSession, user_id: uuid.UUID) -> dict[str, int]:
        result = await db.execute(
            select(CreditAdjustmentSuggestion.status, func.count(CreditAdjustmentSuggestion.id))
            .where(CreditAdjustmentSuggestion.user_id == user_id, CreditAdjustmentSuggestion.status.in_(("suggested", "confirmed")))
            .group_by(CreditAdjustmentSuggestion.status)
        )
        return dict(result.all())


review_moderation_admin_repo = ReviewModerationAdminRepository()
