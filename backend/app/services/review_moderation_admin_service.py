import logging
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.credit_adjustment_suggestion import CreditAdjustmentSuggestion
from app.models.review import Review
from app.repositories.review_moderation_admin_repo import review_moderation_admin_repo as repo
from app.schemas.review_moderation import (
    ModerationJobOut,
    ReviewModerationItem,
    ReviewModerationPage,
    UserCreditOut,
)

logger = logging.getLogger(__name__)

#: Statuses an admin may overturn. ``pending`` is excluded because a job is still in flight and
#: would overwrite the decision; ``not_required`` has no text to judge.
_DECIDABLE = ("needs_review", "collapsed", "accepted")


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _review_item(review: Review, job) -> ReviewModerationItem:
    item = ReviewModerationItem.model_validate(
        {
            "reviewId": review.id,
            "courseId": review.course_id,
            "userId": review.user_id,
            "version": review.version,
            "status": review.moderation_status,
            "reasons": review.moderation_reasons,
            "moderatedVersion": review.moderated_version,
            "moderatedAt": review.moderated_at,
            "semester": review.semester,
            "content": review.content,
        }
    )
    if job is not None:
        item.latest_job = ModerationJobOut.model_validate(job)
    return item


class ReviewModerationAdminService:
    async def list_reviews(self, db: AsyncSession, *, review_status: str, limit: int, offset: int) -> ReviewModerationPage:
        reviews, total = await repo.list_reviews(db, status=review_status, limit=limit, offset=offset)
        jobs = await repo.latest_jobs(db, [r.id for r in reviews])
        return ReviewModerationPage(items=[_review_item(r, jobs.get(r.id)) for r in reviews], total=total)

    async def decide(
        self,
        db: AsyncSession,
        *,
        review_id: int,
        admin_id: uuid.UUID,
        new_status: str,
        review_version: int,
        note: str | None,
    ) -> ReviewModerationItem:
        review = await repo.get_review_for_update(db, review_id)
        if review is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Review {review_id} not found")
        if review.version != review_version:
            raise _conflict("Review changed since it was loaded")
        if review.moderation_status not in _DECIDABLE:
            raise _conflict(f"Review in status {review.moderation_status} cannot be decided manually")
        if review.moderation_status == new_status:
            raise _conflict(f"Review is already {new_status}")

        now = datetime.now(UTC)
        job = (await repo.latest_jobs(db, [review.id])).get(review.id)
        from_status = review.moderation_status
        review.moderation_status = new_status
        review.moderation_reasons = [f"manual:{new_status}"]
        review.moderated_version = review.version
        review.moderated_at = now
        await db.flush()
        await repo.add_action(
            db,
            review_id=review.id,
            review_version=review.version,
            job_id=job.id if job is not None and job.review_version == review.version else None,
            actor_user_id=admin_id,
            from_status=from_status,
            to_status=new_status,
            note=note,
        )
        revoked_ids: list[int] = []
        rejected_ids: list[int] = []
        if new_status == "accepted":
            revoked_ids, rejected_ids = await self._withdraw_penalties(db, review.id, admin_id=admin_id, now=now, note=note)
        logger.info(
            "Manual moderation decision review_id=%s from=%s to=%s admin_id=%s revoked_suggestion_ids=%s rejected_suggestion_ids=%s",
            review.id,
            from_status,
            new_status,
            admin_id,
            revoked_ids,
            rejected_ids,
        )
        item = _review_item(review, job)
        item.revoked_suggestion_ids = revoked_ids
        item.rejected_suggestion_ids = rejected_ids
        return item

    async def _withdraw_penalties(
        self, db: AsyncSession, review_id: int, *, admin_id: uuid.UUID, now: datetime, note: str | None
    ) -> tuple[list[int], list[int]]:
        """A manual acceptance overrules the AI, so its pending or confirmed penalties are withdrawn."""
        reason = "manual_decision:accepted"
        revoked_ids: list[int] = []
        rejected_ids: list[int] = []
        for suggestion in await repo.live_suggestions_for_review_for_update(db, review_id):
            if suggestion.status == "confirmed":
                suggestion.status = "revoked"
                suggestion.revoked_by_user_id = admin_id
                suggestion.revoked_at = now
                suggestion.revoke_reason = f"{reason}: {note}" if note else reason
                revoked_ids.append(suggestion.id)
            else:
                suggestion.status = "rejected"
                suggestion.decided_by_user_id = admin_id
                suggestion.decided_at = now
                suggestion.decision_note = reason
                rejected_ids.append(suggestion.id)
            suggestion.updated_at = now
        await db.flush()
        return revoked_ids, rejected_ids

    async def list_suggestions(self, db: AsyncSession, *, suggestion_status: str, limit: int, offset: int):
        return await repo.list_suggestions(db, status=suggestion_status, limit=limit, offset=offset)

    async def _transition(
        self,
        db: AsyncSession,
        suggestion_id: int,
        *,
        from_status: str,
        to_status: str,
    ) -> CreditAdjustmentSuggestion:
        suggestion = await repo.get_suggestion_for_update(db, suggestion_id)
        if suggestion is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Credit suggestion {suggestion_id} not found")
        if suggestion.status != from_status:
            raise _conflict(f"Suggestion is {suggestion.status}; only {from_status} can become {to_status}")
        suggestion.status = to_status
        suggestion.updated_at = datetime.now(UTC)
        return suggestion

    async def decide_suggestion(
        self, db: AsyncSession, suggestion_id: int, *, admin_id: uuid.UUID, confirm: bool, note: str | None
    ) -> CreditAdjustmentSuggestion:
        suggestion = await self._transition(db, suggestion_id, from_status="suggested", to_status="confirmed" if confirm else "rejected")
        suggestion.decided_by_user_id = admin_id
        suggestion.decided_at = suggestion.updated_at
        suggestion.decision_note = note
        await db.flush()
        logger.info("Credit suggestion %s id=%s admin_id=%s", suggestion.status, suggestion_id, admin_id)
        return suggestion

    async def revoke_suggestion(
        self, db: AsyncSession, suggestion_id: int, *, admin_id: uuid.UUID, reason: str
    ) -> CreditAdjustmentSuggestion:
        suggestion = await self._transition(db, suggestion_id, from_status="confirmed", to_status="revoked")
        suggestion.revoked_by_user_id = admin_id
        suggestion.revoked_at = suggestion.updated_at
        suggestion.revoke_reason = reason
        await db.flush()
        logger.info("Credit suggestion revoked id=%s admin_id=%s", suggestion_id, admin_id)
        return suggestion

    async def user_credit(self, db: AsyncSession, user_id: uuid.UUID) -> UserCreditOut:
        if not await repo.user_exists(db, user_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User {user_id} not found")
        counts = await repo.credit_counts(db, user_id)
        return UserCreditOut(confirmed_penalties=counts.get("confirmed", 0), suggested_penalties=counts.get("suggested", 0))


review_moderation_admin_service = ReviewModerationAdminService()
