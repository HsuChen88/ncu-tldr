import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.course import Course
from app.models.review import Review
from app.models.review_reaction import ReviewReaction

logger = logging.getLogger(__name__)

_LIKE = 1
_DISLIKE = -1


def _to_int(reaction: str) -> int:
    return _LIKE if reaction == "like" else _DISLIKE


def _to_str(value: int) -> str:
    return "like" if value == _LIKE else "dislike"


class ReviewRepository:
    async def list_by_course(self, db: AsyncSession, course_id: int) -> list[tuple[Review, str]]:
        logger.debug("List reviews by course course_id=%s", course_id)
        result = await db.execute(
            select(Review, Course.title)
            .join(Course, Review.course_id == Course.id)
            .where(Review.course_id == course_id, Review.is_deleted.is_(False))
            .options(selectinload(Review.user))
            .order_by(Review.created_at.desc())
        )
        return [(review, course_title) for review, course_title in result.all()]

    async def list_summary_eligible(self, db: AsyncSession, course_id: int) -> list[Review]:
        """Reviews whose current version was accepted by moderation (input set for course summaries)."""
        result = await db.execute(
            select(Review)
            .where(
                Review.course_id == course_id,
                Review.is_deleted.is_(False),
                Review.moderation_status == "accepted",
                Review.moderated_version == Review.version,
            )
            .order_by(Review.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_owned_for_update(self, db: AsyncSession, *, review_id: int, course_id: int, user_id: uuid.UUID) -> Review | None:
        """Lock the author's live review so concurrent edits cannot bump the version twice."""
        result = await db.execute(
            select(Review)
            .where(
                Review.id == review_id,
                Review.course_id == course_id,
                Review.user_id == user_id,
                Review.is_deleted.is_(False),
            )
            .options(selectinload(Review.user))
            .with_for_update(of=Review)
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        db: AsyncSession,
        *,
        course_id: int,
        user_id: uuid.UUID,
        semester: str,
        content: str | None = None,
        gain: int | None = None,
        high_score: int | None = None,
        easiness: int | None = None,
        teacher_style: int | None = None,
        weekly_hours: int | None = None,
        textbook: str | None = None,
    ) -> Review:
        review = Review(
            course_id=course_id,
            user_id=user_id,
            semester=semester,
            content=content,
            gain=gain,
            high_score=high_score,
            easiness=easiness,
            teacher_style=teacher_style,
            weekly_hours=weekly_hours,
            textbook=textbook,
        )
        db.add(review)
        await db.flush()
        await db.refresh(review, attribute_names=["user"])
        logger.info(
            "Review created review_id=%s course_id=%s user_id=%s",
            review.id,
            course_id,
            user_id,
        )
        return review

    async def list_by_user(self, db: AsyncSession, user_id: uuid.UUID) -> list[tuple[Review, str]]:
        logger.debug("List reviews by user user_id=%s", user_id)
        result = await db.execute(
            select(Review, Course.title)
            .join(Course, Review.course_id == Course.id)
            .where(Review.user_id == user_id, Review.is_deleted.is_(False))
            .options(selectinload(Review.user))
            .order_by(Review.created_at.desc())
        )
        return [(row[0], row[1]) for row in result.all()]

    async def react(
        self,
        db: AsyncSession,
        *,
        review_id: int,
        user_id: uuid.UUID,
        reaction: str,
    ) -> tuple[Review, str | None] | None:
        logger.debug(
            "React to review review_id=%s user_id=%s reaction=%s",
            review_id,
            user_id,
            reaction,
        )
        result = await db.execute(select(Review).where(Review.id == review_id, Review.is_deleted.is_(False)))
        review = result.scalar_one_or_none()
        if review is None:
            logger.warning("React target review not found review_id=%s", review_id)
            return None

        existing_result = await db.execute(
            select(ReviewReaction).where(
                ReviewReaction.user_id == user_id,
                ReviewReaction.review_id == review_id,
            )
        )
        existing = existing_result.scalar_one_or_none()
        reaction_int = _to_int(reaction)

        if existing is not None:
            if existing.reaction == reaction_int:
                await db.delete(existing)
                if reaction_int == _LIKE:
                    review.likes = max(0, review.likes - 1)
                else:
                    review.dislikes = max(0, review.dislikes - 1)
                user_reaction = None
            else:
                if reaction_int == _LIKE:
                    review.likes += 1
                    review.dislikes = max(0, review.dislikes - 1)
                else:
                    review.dislikes += 1
                    review.likes = max(0, review.likes - 1)
                existing.reaction = reaction_int
                user_reaction = reaction
        else:
            db.add(ReviewReaction(user_id=user_id, review_id=review_id, reaction=reaction_int))
            if reaction_int == _LIKE:
                review.likes += 1
            else:
                review.dislikes += 1
            user_reaction = reaction

        await db.flush()
        logger.debug(
            "Review reaction updated review_id=%s likes=%s dislikes=%s user_reaction=%s",
            review.id,
            review.likes,
            review.dislikes,
            user_reaction,
        )
        return review, user_reaction

    async def get_user_reactions(
        self,
        db: AsyncSession,
        *,
        user_id: uuid.UUID,
        review_ids: list[int],
    ) -> dict[int, str]:
        if not review_ids:
            return {}
        result = await db.execute(
            select(ReviewReaction).where(
                ReviewReaction.user_id == user_id,
                ReviewReaction.review_id.in_(review_ids),
            )
        )
        return {r.review_id: _to_str(r.reaction) for r in result.scalars().all()}

    async def soft_delete(
        self,
        db: AsyncSession,
        *,
        review_id: int,
        course_id: int,
        user_id: uuid.UUID,
    ) -> bool:
        logger.debug(
            "Soft delete review requested review_id=%s course_id=%s user_id=%s",
            review_id,
            course_id,
            user_id,
        )
        result = await db.execute(
            select(Review).where(
                Review.id == review_id,
                Review.course_id == course_id,
                Review.user_id == user_id,
                Review.is_deleted.is_(False),
            )
        )
        review = result.scalar_one_or_none()
        if review is None:
            logger.warning(
                "Soft delete review target not found review_id=%s course_id=%s user_id=%s",
                review_id,
                course_id,
                user_id,
            )
            return False

        review.is_deleted = True
        review.deleted_at = datetime.now(UTC)
        review.deleted_by_user_id = user_id
        await db.flush()
        logger.info("Review soft deleted review_id=%s user_id=%s", review_id, user_id)
        return True


review_repo = ReviewRepository()
