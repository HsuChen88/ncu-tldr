import logging
import uuid
from datetime import UTC, date, datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.credit_adjustment_suggestion import CreditAdjustmentSuggestion
from app.models.review import Review
from app.repositories.point_ledger_repo import point_ledger_repo
from app.repositories.review_moderation_admin_repo import review_moderation_admin_repo as repo
from app.schemas.review_moderation import (
    CreditSuggestionCounts,
    CreditSuggestionOut,
    CreditSuggestionPage,
    ErrorCodeCount,
    JobStatusCounts,
    ModerationActionOut,
    ModerationJobOut,
    ModerationStatsOut,
    ReviewHistoryOut,
    ReviewModerationItem,
    ReviewModerationPage,
    ReviewStatusCounts,
    StatsDailyBucket,
    StatsTotals,
    StatsWindow,
    UserCreditOut,
    VersionCount,
)
from app.services import credit_score_service
from app.services.review_points_service import reconcile_review_points

logger = logging.getLogger(__name__)

#: Statuses an admin may overturn. ``pending`` is excluded because a job is still in flight and
#: would overwrite the decision; ``not_required`` has no text to judge.
_DECIDABLE = ("needs_review", "collapsed", "accepted")


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


#: Taipei has no DST, so a fixed offset matches the SQL ``AT TIME ZONE 'Asia/Taipei'`` day bucketing.
_TAIPEI = timezone(timedelta(hours=8))


def _suggestion_out(row) -> CreditSuggestionOut:
    suggestion, display_name, course_id, course_title, review_content = row
    extras = {
        "user_display_name": display_name,
        "course_id": course_id,
        "course_title": course_title,
        "review_content": review_content,
    }
    data = {name: getattr(suggestion, name) for name in CreditSuggestionOut.model_fields if name not in extras}
    return CreditSuggestionOut.model_validate({**data, **extras})


def _review_item(review: Review, course_title: str, user_display_name: str | None, job) -> ReviewModerationItem:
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
            "courseTitle": course_title,
            "userDisplayName": user_display_name,
            "createdAt": review.created_at,
            "updatedAt": review.updated_at,
        }
    )
    if job is not None:
        item.latest_job = ModerationJobOut.model_validate(job)
    return item


class ReviewModerationAdminService:
    async def list_reviews(
        self, db: AsyncSession, *, review_status: str, course_id: int | None = None, limit: int, offset: int
    ) -> ReviewModerationPage:
        rows, total = await repo.list_reviews(db, status=review_status, course_id=course_id, limit=limit, offset=offset)
        jobs = await repo.latest_jobs(db, [r.id for r, _, _ in rows])
        return ReviewModerationPage(items=[_review_item(r, title, name, jobs.get(r.id)) for r, title, name in rows], total=total)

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
        review.updated_at = now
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
        await reconcile_review_points(db, review)
        logger.info(
            "Manual moderation decision review_id=%s from=%s to=%s admin_id=%s revoked_suggestion_ids=%s rejected_suggestion_ids=%s",
            review.id,
            from_status,
            new_status,
            admin_id,
            revoked_ids,
            rejected_ids,
        )
        _, course_title, user_display_name = await repo.review_row(db, review.id)  # type: ignore[misc]
        item = _review_item(review, course_title, user_display_name, job)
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
                await credit_score_service.reverse_penalty(db, suggestion, actor=admin_id, note=suggestion.revoke_reason)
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

    async def list_suggestions(self, db: AsyncSession, *, suggestion_status: str, limit: int, offset: int) -> CreditSuggestionPage:
        rows, total = await repo.list_suggestions(db, status=suggestion_status, limit=limit, offset=offset)
        return CreditSuggestionPage(items=[_suggestion_out(r) for r in rows], total=total)

    async def _suggestion_view(self, db: AsyncSession, suggestion_id: int) -> CreditSuggestionOut:
        return _suggestion_out(await repo.suggestion_row(db, suggestion_id))

    async def review_history(self, db: AsyncSession, review_id: int) -> ReviewHistoryOut:
        row = await repo.review_row(db, review_id)
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Review {review_id} not found")
        review, course_title, user_display_name = row
        jobs = await repo.jobs_for_review(db, review_id)
        actions = await repo.actions_for_review(db, review_id)
        suggestions = await repo.suggestions_for_review(db, review_id)
        action_outs = []
        for action, actor_name in actions:
            data = {name: getattr(action, name) for name in ModerationActionOut.model_fields if name != "actor_display_name"}
            action_outs.append(ModerationActionOut.model_validate({**data, "actor_display_name": actor_name}))
        return ReviewHistoryOut(
            review=_review_item(review, course_title, user_display_name, jobs[0] if jobs else None),
            jobs=[ModerationJobOut.model_validate(j) for j in jobs],
            actions=action_outs,
            credit_suggestions=[_suggestion_out(r) for r in suggestions],
        )

    async def stats(self, db: AsyncSession, *, days: int) -> ModerationStatsOut:
        today = datetime.now(_TAIPEI).date()
        first_day = today - timedelta(days=days - 1)
        since = datetime(first_day.year, first_day.month, first_day.day, tzinfo=_TAIPEI)

        review_counts = await repo.review_status_counts(db)
        job_counts = await repo.job_status_counts(db)
        suggestion_counts = await repo.suggestion_status_counts(db)
        w = await repo.window_summary(db, since)
        manual = await repo.manual_decisions_since(db, since)
        totals = await repo.totals(db)
        buckets = await repo.daily_buckets(db, since)
        errors = await repo.error_codes(db, since)
        versions = await repo.versions(db, since)

        daily = []
        for offset in range(days):
            day: date = first_day + timedelta(days=offset)
            accepted, collapsed, needs_review, failed, cost = buckets.get(day, (0, 0, 0, 0, 0))
            daily.append(
                StatsDailyBucket(
                    date=day.isoformat(),
                    accepted=accepted,
                    collapsed=collapsed,
                    needs_review=needs_review,
                    failed=failed,
                    estimated_cost_usd=float(cost),
                )
            )
        return ModerationStatsOut(
            days=days,
            review_status_counts=ReviewStatusCounts(
                pending=review_counts.get("pending", 0),
                accepted=review_counts.get("accepted", 0),
                collapsed=review_counts.get("collapsed", 0),
                needs_review=review_counts.get("needs_review", 0),
                not_required=review_counts.get("not_required", 0),
            ),
            job_status_counts=JobStatusCounts(**{k: v for k, v in job_counts.items() if k in JobStatusCounts.model_fields}),
            credit_suggestion_counts=CreditSuggestionCounts(
                **{k: v for k, v in suggestion_counts.items() if k in CreditSuggestionCounts.model_fields}
            ),
            window=StatsWindow(
                jobs_finished=w[0],
                succeeded=w[1],
                failed=w[2],
                retried_jobs=w[3],
                avg_duration_ms=float(w[4]) if w[4] is not None else None,
                prompt_tokens=int(w[5]),
                completion_tokens=int(w[6]),
                estimated_cost_usd=float(w[7]),
                manual_decisions=manual,
            ),
            totals=StatsTotals(jobs_finished=totals[0], prompt_tokens=int(totals[1]), estimated_cost_usd=float(totals[2])),
            daily=daily,
            error_codes=[ErrorCodeCount(code=c, count=n) for c, n in errors],
            versions=[VersionCount(model_version=m, rule_version=r, question_set_version=q, count=n) for m, r, q, n in versions],
        )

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
    ) -> CreditSuggestionOut:
        suggestion = await self._transition(db, suggestion_id, from_status="suggested", to_status="confirmed" if confirm else "rejected")
        suggestion.decided_by_user_id = admin_id
        suggestion.decided_at = suggestion.updated_at
        suggestion.decision_note = note
        await db.flush()
        if confirm:
            await credit_score_service.record_penalty(db, suggestion, actor=admin_id)
        logger.info("Credit suggestion %s id=%s admin_id=%s", suggestion.status, suggestion_id, admin_id)
        return await self._suggestion_view(db, suggestion_id)

    async def revoke_suggestion(self, db: AsyncSession, suggestion_id: int, *, admin_id: uuid.UUID, reason: str) -> CreditSuggestionOut:
        suggestion = await self._transition(db, suggestion_id, from_status="confirmed", to_status="revoked")
        suggestion.revoked_by_user_id = admin_id
        suggestion.revoked_at = suggestion.updated_at
        suggestion.revoke_reason = reason
        await db.flush()
        await credit_score_service.reverse_penalty(db, suggestion, actor=admin_id, note=reason)
        logger.info("Credit suggestion revoked id=%s admin_id=%s", suggestion_id, admin_id)
        return await self._suggestion_view(db, suggestion_id)

    async def user_credit(self, db: AsyncSession, user_id: uuid.UUID) -> UserCreditOut:
        if not await repo.user_exists(db, user_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User {user_id} not found")
        counts = await repo.credit_counts(db, user_id)
        return UserCreditOut(
            confirmed_penalties=counts.get("confirmed", 0),
            suggested_penalties=counts.get("suggested", 0),
            credit_score=await credit_score_service.current_score(db, user_id),
            points_balance=await point_ledger_repo.balance(db, user_id),
        )


review_moderation_admin_service = ReviewModerationAdminService()
