import logging
import uuid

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
