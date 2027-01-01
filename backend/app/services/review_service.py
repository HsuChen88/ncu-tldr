import logging
import uuid
from datetime import UTC, datetime

from arq import ArqRedis
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.review import Review
from app.models.user import User
from app.repositories.course_repo import course_repo
from app.repositories.review_repo import review_repo
from app.schemas.reaction import ReactionResponse
from app.schemas.review import CourseCommentOut, MyReviewOut, RatingsOut, ReviewCreate, ReviewUpdate
from app.services.review_moderation_service import enqueue_moderation_job, request_moderation
from app.services.review_points_service import reconcile_review_points

logger = logging.getLogger(__name__)


def review_title(semester: str, course_title: str) -> str:
    return f"[{semester}] {course_title}"


def _build_ratings(review: Review) -> RatingsOut | None:
    if not any(v is not None for v in [review.gain, review.high_score, review.easiness, review.teacher_style]):
        return None
    return RatingsOut(
        gain=float(review.gain) if review.gain is not None else None,
        high_score=float(review.high_score) if review.high_score is not None else None,
        easiness=float(review.easiness) if review.easiness is not None else None,
        teacher_style=float(review.teacher_style) if review.teacher_style is not None else None,
    )


def _review_to_out(
    review: Review,
    course_title: str,
    current_user_id: str | None = None,
    user_reaction: str | None = None,
) -> CourseCommentOut:
    user_name = review.user.display_name if review.user else "Unknown"
    can_delete = (
        not review.is_deleted and current_user_id is not None and review.user_id is not None and str(review.user_id) == current_user_id
    )
    return CourseCommentOut(
        id=review.id,
        user=user_name,
        title=review_title(review.semester, course_title),
        content=review.content,
        date=review.created_at.isoformat(),
        likes=review.likes,
        dislikes=review.dislikes,
        parent_id=None,
        is_deleted=review.is_deleted,
        can_delete=can_delete,
        user_reaction=user_reaction,
        ratings=_build_ratings(review),
        semester=review.semester,
        weekly_hours=review.weekly_hours,
        textbook=review.textbook,
        is_collapsed=review.moderation_status == "collapsed",
        is_under_review=review.moderation_status == "needs_review",
    )


_RATING_FIELDS = ("gain", "high_score", "easiness", "teacher_style")


_MODERATED_FIELDS = frozenset({"content", "semester"})


class ReviewService:
    async def list_reviews(
        self,
        db: AsyncSession,
        course_id: int,
        current_user: User | None,
    ) -> list[CourseCommentOut]:
        logger.debug("List reviews service course_id=%s", course_id)
        reviews = await review_repo.list_by_course(db, course_id)
        current_user_id = str(current_user.id) if current_user else None

        user_reactions: dict[int, str] = {}
        if current_user is not None:
            user_reactions = await review_repo.get_user_reactions(
                db,
                user_id=current_user.id,
                review_ids=[review.id for review, _ in reviews],
            )

        return [_review_to_out(review, course_title, current_user_id, user_reactions.get(review.id)) for review, course_title in reviews]

    async def create_review(
        self,
        db: AsyncSession,
        course_id: int,
        user: User,
        data: ReviewCreate,
        arq: ArqRedis,
    ) -> CourseCommentOut:
        logger.info("Create review service course_id=%s user_id=%s", course_id, user.id)
        course = await course_repo.get_by_id(db, course_id)
        if course is None:
            logger.warning("Create review failed: course not found course_id=%s", course_id)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Course {course_id} not found",
            )
        ratings = data.ratings
        review = await review_repo.create(
            db,
            course_id=course_id,
            user_id=user.id,
            semester=data.semester,
            content=data.content,
            gain=ratings.gain or None if ratings else None,
            high_score=ratings.high_score or None if ratings else None,
            easiness=ratings.easiness or None if ratings else None,
            teacher_style=ratings.teacher_style or None if ratings else None,
            weekly_hours=data.weekly_hours,
            textbook=data.textbook,
        )
        job_id = await request_moderation(db, review, previous_status=None)
        await reconcile_review_points(db, review)
        # Build the response before commit/enqueue: a failed enqueue rolls the session back.
        out = _review_to_out(review, course.title, str(user.id))
        review_id, user_id = review.id, user.id
        await db.commit()
        if job_id is not None:
            await enqueue_moderation_job(db, arq, job_id, defer_seconds=0)
        logger.info("Create review succeeded review_id=%s user_id=%s", review_id, user_id)
        return out

    async def update_review(
        self,
        db: AsyncSession,
        *,
        course_id: int,
        review_id: int,
        user: User,
        data: ReviewUpdate,
        arq: ArqRedis,
    ) -> CourseCommentOut:
        user_id = user.id  # a failed enqueue rolls the session back and expires ``user``
        logger.info("Update review service course_id=%s review_id=%s user_id=%s", course_id, review_id, user_id)
        review = await review_repo.get_owned_for_update(db, review_id=review_id, course_id=course_id, user_id=user.id)
        if review is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Review {review_id} not found")
        course = await course_repo.get_by_id(db, course_id)
        if course is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Course {course_id} not found")

        sent = data.model_fields_set
        changes: dict[str, object] = {}
        if "semester" in sent:
            changes["semester"] = data.semester
        if "content" in sent:
            changes["content"] = data.content
        if "weekly_hours" in sent:
            changes["weekly_hours"] = data.weekly_hours
        if "textbook" in sent:
            changes["textbook"] = data.textbook
        if "ratings" in sent:
            if data.ratings is None:
                changes.update(dict.fromkeys(_RATING_FIELDS))
            else:
                for name in data.ratings.model_fields_set:
                    changes[name] = getattr(data.ratings, name) or None

        changed = {name: value for name, value in changes.items() if getattr(review, name) != value}
        if not changed:
            reactions = await review_repo.get_user_reactions(db, user_id=user.id, review_ids=[review.id])
            return _review_to_out(review, course.title, str(user.id), reactions.get(review.id))

        def after(name: str):
            return changed[name] if name in changed else getattr(review, name)

        has_detail = (
            any(after(name) is not None for name in _RATING_FIELDS)
            or after("weekly_hours") is not None
            or (after("textbook") or "").strip()
            or (after("content") or "").strip()
        )
        if not has_detail:
            raise HTTPException(status_code=422, detail="請至少填寫一項評價內容")

        previous_status = review.moderation_status
        for name, value in changed.items():
            setattr(review, name, value)
        review.updated_at = datetime.now(UTC)
        job_id = None
        # Only the text and semester feed Jev; rating/hours/textbook edits keep the
        # current version and moderation result instead of paying for a re-review.
        if _MODERATED_FIELDS & changed.keys():
            review.version += 1
            await db.flush()
            job_id = await request_moderation(db, review, previous_status=previous_status)
            await reconcile_review_points(db, review)
        else:
            await db.flush()
        reactions = await review_repo.get_user_reactions(db, user_id=user.id, review_ids=[review.id])
        out = _review_to_out(review, course.title, str(user.id), reactions.get(review.id))
        await db.commit()
        if job_id is not None:
            await enqueue_moderation_job(db, arq, job_id, defer_seconds=get_settings().review_moderation_debounce_seconds)
        logger.info("Update review succeeded review_id=%s user_id=%s", review_id, user_id)
        return out

    async def list_my_reviews(self, db: AsyncSession, user: User) -> list[MyReviewOut]:
        logger.debug("List my reviews service user_id=%s", user.id)
        rows = await review_repo.list_by_user(db, user.id)
        return [
            MyReviewOut(
                id=review.id,
                user=review.user.display_name if review.user else "Unknown",
                title=review_title(review.semester, course_title),
                content=review.content,
                date=review.created_at.isoformat(),
                likes=review.likes,
                dislikes=review.dislikes,
                parent_id=None,
                is_deleted=review.is_deleted,
                can_delete=not review.is_deleted,
                ratings=_build_ratings(review),
                semester=review.semester,
                weekly_hours=review.weekly_hours,
                textbook=review.textbook,
                course_name=course_title,
                course_id=review.course_id,
                is_collapsed=review.moderation_status == "collapsed",
                is_under_review=review.moderation_status == "needs_review",
                moderation_status=review.moderation_status,
            )
            for review, course_title in rows
        ]

    async def react_to_review(
        self,
        db: AsyncSession,
        review_id: int,
        user_id: uuid.UUID,
        reaction: str,
    ) -> ReactionResponse:
        logger.debug(
            "React to review service review_id=%s user_id=%s reaction=%s",
            review_id,
            user_id,
            reaction,
        )
        result = await review_repo.react(db, review_id=review_id, user_id=user_id, reaction=reaction)
        if result is None:
            logger.warning("React to review failed: review not found review_id=%s", review_id)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Review {review_id} not found",
            )
        review, user_reaction = result
        return ReactionResponse(
            likes=review.likes,
            dislikes=review.dislikes,
            user_reaction=user_reaction,
        )

    async def soft_delete_review(
        self,
        db: AsyncSession,
        *,
        course_id: int,
        review_id: int,
        user: User,
    ) -> None:
        logger.debug(
            "Soft delete review service course_id=%s review_id=%s user_id=%s",
            course_id,
            review_id,
            user.id,
        )
        deleted = await review_repo.soft_delete(
            db,
            review_id=review_id,
            course_id=course_id,
            user_id=user.id,
        )
        if not deleted:
            logger.warning(
                "Soft delete review failed: not found review_id=%s course_id=%s user_id=%s",
                review_id,
                course_id,
                user.id,
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Review {review_id} not found",
            )
        review = await db.get(Review, review_id)
        if review is not None:
            await reconcile_review_points(db, review)
        logger.info("Soft delete review succeeded review_id=%s user_id=%s", review_id, user.id)


review_service = ReviewService()
