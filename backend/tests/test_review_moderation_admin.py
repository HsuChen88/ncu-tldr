import uuid
from decimal import Decimal

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.course import Course
from app.models.credit_adjustment_suggestion import CreditAdjustmentSuggestion
from app.models.review import Review
from app.models.review_moderation_action import ReviewModerationAction
from app.models.review_moderation_job import ReviewModerationJob
from app.models.user import User
from tests.conftest import _login

BASE = "/api/v1/admin"


async def _review(db: AsyncSession, world: dict, status: str = "needs_review", version: int = 1) -> Review:
    review = Review(
        course_id=world["course_id"],
        user_id=world["author_id"],
        semester="114-1",
        content="text",
        version=version,
        moderation_status=status,
        moderation_reasons=["uncertain:course_related_info"],
    )
    db.add(review)
    await db.commit()
    return review


async def _suggestion(db: AsyncSession, world: dict, status: str = "suggested") -> CreditAdjustmentSuggestion:
    review = await _review(db, world, "collapsed")
    s = CreditAdjustmentSuggestion(
        user_id=world["author_id"], review_id=review.id, review_version=1, reason_codes=["irrelevant_or_ad"], status=status
    )
    db.add(s)
    await db.commit()
    return s


class TestAuthorization:
    @pytest.mark.asyncio
    async def test_non_admin_forbidden(self, client, verification_token) -> None:
        await _login(client, verification_token)
        assert (await client.get(f"{BASE}/review-moderation")).status_code == 403
        assert (await client.get(f"{BASE}/credit-suggestions")).status_code == 403
        assert (
            await client.post(f"{BASE}/review-moderation/1/decision", json={"status": "accepted", "reviewVersion": 1})
        ).status_code == 403
        assert (await client.post(f"{BASE}/credit-suggestions/1/confirm")).status_code == 403
        assert (await client.get(f"{BASE}/users/{uuid.uuid4()}/credit")).status_code == 403

    @pytest.mark.asyncio
    async def test_anonymous_rejected(self, client) -> None:
        assert (await client.get(f"{BASE}/review-moderation")).status_code in (401, 403)


class TestReviewList:
    @pytest.mark.asyncio
    async def test_default_and_status_filter_with_latest_job(self, client, db, admin, world) -> None:
        needs = await _review(db, world, "needs_review")
        await _review(db, world, "collapsed")
        db.add(
            ReviewModerationJob(
                review_id=needs.id, review_version=1, idempotency_key=f"review:{needs.id}:v1", status="succeeded", outcome="needs_review"
            )
        )
        await db.commit()

        body = (await client.get(f"{BASE}/review-moderation", params={"limit": 200})).json()
        ids = {i["reviewId"]: i for i in body["items"]}
        assert needs.id in ids
        assert all(i["status"] == "needs_review" for i in body["items"])
        assert body["total"] >= 1
        item = ids[needs.id]
        assert item["latestJob"]["outcome"] == "needs_review"
        assert item["reasons"] == ["uncertain:course_related_info"]
        assert item["courseId"] == world["course_id"]

        collapsed = (await client.get(f"{BASE}/review-moderation", params={"status": "collapsed", "limit": 200})).json()
        assert all(i["status"] == "collapsed" for i in collapsed["items"])
        assert needs.id not in {i["reviewId"] for i in collapsed["items"]}

    @pytest.mark.asyncio
    async def test_pagination_and_invalid_status(self, client, db, admin, world) -> None:
        for _ in range(3):
            await _review(db, world, "pending")
        page = (await client.get(f"{BASE}/review-moderation", params={"status": "pending", "limit": 2})).json()
        assert len(page["items"]) == 2
        assert page["total"] >= 3
        assert (await client.get(f"{BASE}/review-moderation", params={"status": "bogus"})).status_code == 422


class TestDecision:
    @pytest.mark.asyncio
    async def test_decision_updates_review_and_writes_action(self, client, db, admin, world) -> None:
        review = await _review(db, world, "needs_review")
        resp = await client.post(
            f"{BASE}/review-moderation/{review.id}/decision", json={"status": "accepted", "reviewVersion": 1, "note": "looks fine"}
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "accepted"
        await db.refresh(review)
        assert review.moderation_status == "accepted"
        assert review.moderation_reasons == ["manual:accepted"]
        assert review.moderated_version == 1
        assert review.moderated_at is not None
        action = (await db.execute(select(ReviewModerationAction).where(ReviewModerationAction.review_id == review.id))).scalar_one()
        assert (action.from_status, action.to_status, action.note, action.actor_user_id) == (
            "needs_review",
            "accepted",
            "looks fine",
            admin.id,
        )
        credit = (await db.execute(select(CreditAdjustmentSuggestion).where(CreditAdjustmentSuggestion.review_id == review.id))).first()
        assert credit is None

    @staticmethod
    async def _suggestion_on(db, world, review, status: str) -> CreditAdjustmentSuggestion:
        s = CreditAdjustmentSuggestion(
            user_id=world["author_id"], review_id=review.id, review_version=1, reason_codes=["irrelevant_or_ad"], status=status
        )
        db.add(s)
        await db.commit()
        return s

    @pytest.mark.asyncio
    async def test_accept_revokes_confirmed_penalty(self, client, db, admin, world) -> None:
        review = await _review(db, world, "collapsed")
        s = await self._suggestion_on(db, world, review, "confirmed")
        resp = await client.post(
            f"{BASE}/review-moderation/{review.id}/decision", json={"status": "accepted", "reviewVersion": 1, "note": "ok"}
        )
        assert resp.status_code == 200
        assert resp.json()["revokedSuggestionIds"] == [s.id]
        assert resp.json()["rejectedSuggestionIds"] == []
        await db.refresh(s)
        assert s.status == "revoked"
        assert s.revoked_by_user_id == admin.id
        assert s.revoked_at is not None
        assert s.revoke_reason == "manual_decision:accepted: ok"
        credit = await client.get(f"{BASE}/users/{world['author_id']}/credit")
        assert credit.json()["confirmedPenalties"] == 0

    @pytest.mark.asyncio
    async def test_accept_without_note_uses_bare_reason(self, client, db, admin, world) -> None:
        review = await _review(db, world, "collapsed")
        s = await self._suggestion_on(db, world, review, "confirmed")
        resp = await client.post(f"{BASE}/review-moderation/{review.id}/decision", json={"status": "accepted", "reviewVersion": 1})
        assert resp.status_code == 200
        await db.refresh(s)
        assert s.revoke_reason == "manual_decision:accepted"

    @pytest.mark.asyncio
    async def test_accept_rejects_suggested_penalty(self, client, db, admin, world) -> None:
        review = await _review(db, world, "needs_review")
        s = await self._suggestion_on(db, world, review, "suggested")
        resp = await client.post(f"{BASE}/review-moderation/{review.id}/decision", json={"status": "accepted", "reviewVersion": 1})
        assert resp.status_code == 200
        assert resp.json()["rejectedSuggestionIds"] == [s.id]
        await db.refresh(s)
        assert s.status == "rejected"
        assert s.decided_by_user_id == admin.id
        assert s.decided_at is not None
        assert s.decision_note == "manual_decision:accepted"

    @pytest.mark.asyncio
    async def test_accept_without_suggestions_ok(self, client, db, admin, world) -> None:
        review = await _review(db, world, "needs_review")
        resp = await client.post(f"{BASE}/review-moderation/{review.id}/decision", json={"status": "accepted", "reviewVersion": 1})
        assert resp.status_code == 200
        assert resp.json()["revokedSuggestionIds"] == []
        assert resp.json()["rejectedSuggestionIds"] == []

    @pytest.mark.asyncio
    async def test_collapse_leaves_suggestions_untouched(self, client, db, admin, world) -> None:
        review = await _review(db, world, "needs_review")
        s = await self._suggestion_on(db, world, review, "suggested")
        resp = await client.post(f"{BASE}/review-moderation/{review.id}/decision", json={"status": "collapsed", "reviewVersion": 1})
        assert resp.status_code == 200
        assert resp.json()["revokedSuggestionIds"] == []
        await db.refresh(s)
        assert s.status == "suggested"
        assert s.decided_by_user_id is None

    @pytest.mark.asyncio
    async def test_accept_keeps_already_revoked_suggestion(self, client, db, admin, world) -> None:
        review = await _review(db, world, "collapsed")
        s = await self._suggestion_on(db, world, review, "revoked")
        resp = await client.post(f"{BASE}/review-moderation/{review.id}/decision", json={"status": "accepted", "reviewVersion": 1})
        assert resp.status_code == 200
        assert resp.json()["revokedSuggestionIds"] == []
        await db.refresh(s)
        assert s.status == "revoked"
        assert s.revoked_by_user_id is None
        assert s.revoke_reason is None

    @pytest.mark.asyncio
    async def test_version_mismatch_409(self, client, db, admin, world) -> None:
        review = await _review(db, world, "needs_review", version=2)
        resp = await client.post(f"{BASE}/review-moderation/{review.id}/decision", json={"status": "collapsed", "reviewVersion": 1})
        assert resp.status_code == 409
        await db.refresh(review)
        assert review.moderation_status == "needs_review"

    @pytest.mark.asyncio
    async def test_invalid_states_and_unknown(self, client, db, admin, world) -> None:
        pending = await _review(db, world, "pending")
        same = await _review(db, world, "accepted")
        assert (
            await client.post(f"{BASE}/review-moderation/{pending.id}/decision", json={"status": "accepted", "reviewVersion": 1})
        ).status_code == 409
        assert (
            await client.post(f"{BASE}/review-moderation/{same.id}/decision", json={"status": "accepted", "reviewVersion": 1})
        ).status_code == 409
        assert (
            await client.post(f"{BASE}/review-moderation/99999999/decision", json={"status": "accepted", "reviewVersion": 1})
        ).status_code == 404
        assert (
            await client.post(f"{BASE}/review-moderation/{same.id}/decision", json={"status": "pending", "reviewVersion": 1})
        ).status_code == 422


class TestEnrichedPayloads:
    @pytest.mark.asyncio
    async def test_review_item_and_job_fields(self, client, db, admin, world) -> None:
        review = await _review(db, world, "needs_review")
        db.add(
            ReviewModerationJob(
                review_id=review.id,
                review_version=1,
                idempotency_key=f"review:{review.id}:v1",
                status="succeeded",
                outcome="needs_review",
                attempts=2,
                duration_ms=1234,
                prompt_tokens=10,
                completion_tokens=5,
                estimated_cost_usd=Decimal("0.001500"),
            )
        )
        await db.commit()
        body = (await client.get(f"{BASE}/review-moderation", params={"limit": 200})).json()
        item = next(i for i in body["items"] if i["reviewId"] == review.id)
        assert item["courseTitle"] == "Admin course"
        assert item["userDisplayName"] == "author"
        assert item["createdAt"] and item["updatedAt"]
        job = item["latestJob"]
        assert job["createdAt"]
        assert job["startedAt"] is None
        assert (job["durationMs"], job["promptTokens"], job["completionTokens"]) == (1234, 10, 5)
        assert job["estimatedCostUsd"] == pytest.approx(0.0015)

    @pytest.mark.asyncio
    async def test_not_required_and_course_filters(self, client, db, admin, world) -> None:
        other = Course(
            class_no=f"ADM-{uuid.uuid4()}", subject_code="ADM", section="B", teacher_key="", title="Other", credit=3, course_type="ELECTIVE"
        )
        db.add(other)
        await db.commit()
        mine = await _review(db, world, "not_required")
        theirs = await _review(db, {**world, "course_id": other.id}, "not_required")
        body = (
            await client.get(f"{BASE}/review-moderation", params={"status": "not_required", "courseId": world["course_id"], "limit": 200})
        ).json()
        ids = {i["reviewId"] for i in body["items"]}
        assert mine.id in ids
        assert theirs.id not in ids
        assert body["total"] == len(body["items"])

    @pytest.mark.asyncio
    async def test_list_orders_by_newest_update(self, client, db, admin, world) -> None:
        old = await _review(db, world, "needs_review")
        new = await _review(db, world, "needs_review")
        await db.execute(text("UPDATE reviews SET updated_at = now() - interval '1 day' WHERE id = :i"), {"i": new.id})
        await db.commit()
        ids = [i["reviewId"] for i in (await client.get(f"{BASE}/review-moderation", params={"limit": 200})).json()["items"]]
        assert ids.index(old.id) < ids.index(new.id)

    @pytest.mark.asyncio
    async def test_suggestion_fields_on_list_and_decision(self, client, db, admin, world) -> None:
        s = await _suggestion(db, world)
        body = (await client.get(f"{BASE}/credit-suggestions", params={"limit": 200})).json()
        item = next(i for i in body["items"] if i["id"] == s.id)
        assert item["userDisplayName"] == "author"
        assert item["courseId"] == world["course_id"]
        assert item["courseTitle"] == "Admin course"
        assert item["reviewContent"] == "text"
        resp = (await client.post(f"{BASE}/credit-suggestions/{s.id}/confirm")).json()
        assert resp["courseTitle"] == "Admin course"
        assert resp["reviewContent"] == "text"

    @pytest.mark.asyncio
    async def test_decision_response_has_enriched_fields(self, client, db, admin, world) -> None:
        review = await _review(db, world, "needs_review")
        resp = await client.post(f"{BASE}/review-moderation/{review.id}/decision", json={"status": "accepted", "reviewVersion": 1})
        assert resp.status_code == 200
        assert resp.json()["courseTitle"] == "Admin course"
        assert resp.json()["updatedAt"]


class TestCreditSuggestions:
    @pytest.mark.asyncio
    async def test_list_filters(self, client, db, admin, world) -> None:
        s = await _suggestion(db, world, "suggested")
        c = await _suggestion(db, world, "confirmed")
        body = (await client.get(f"{BASE}/credit-suggestions", params={"limit": 200})).json()
        assert s.id in {i["id"] for i in body["items"]}
        assert all(i["status"] == "suggested" for i in body["items"])
        confirmed = (await client.get(f"{BASE}/credit-suggestions", params={"status": "confirmed", "limit": 200})).json()
        assert c.id in {i["id"] for i in confirmed["items"]}
        assert confirmed["items"][0]["reasonCodes"]

    @pytest.mark.asyncio
    async def test_confirm_and_reject(self, client, db, admin, world) -> None:
        a = await _suggestion(db, world)
        b = await _suggestion(db, world)
        resp = await client.post(f"{BASE}/credit-suggestions/{a.id}/confirm", json={"note": "ok"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "confirmed"
        assert resp.json()["decisionNote"] == "ok"
        assert resp.json()["decidedByUserId"] == str(admin.id)
        resp = await client.post(f"{BASE}/credit-suggestions/{b.id}/reject")
        assert resp.status_code == 200
        assert resp.json()["status"] == "rejected"

    @pytest.mark.asyncio
    async def test_invalid_transitions_409(self, client, db, admin, world) -> None:
        rejected = await _suggestion(db, world, "rejected")
        suggested = await _suggestion(db, world, "suggested")
        confirmed = await _suggestion(db, world, "confirmed")
        assert (await client.post(f"{BASE}/credit-suggestions/{rejected.id}/confirm")).status_code == 409
        assert (await client.post(f"{BASE}/credit-suggestions/{confirmed.id}/reject")).status_code == 409
        assert (await client.post(f"{BASE}/credit-suggestions/{confirmed.id}/confirm")).status_code == 409
        assert (await client.post(f"{BASE}/credit-suggestions/{suggested.id}/revoke", json={"reason": "r"})).status_code == 409
        assert (await client.post(f"{BASE}/credit-suggestions/99999999/confirm")).status_code == 404

    @pytest.mark.asyncio
    async def test_revoke_requires_reason(self, client, db, admin, world) -> None:
        confirmed = await _suggestion(db, world, "confirmed")
        assert (await client.post(f"{BASE}/credit-suggestions/{confirmed.id}/revoke", json={})).status_code == 422
        assert (await client.post(f"{BASE}/credit-suggestions/{confirmed.id}/revoke", json={"reason": ""})).status_code == 422
        resp = await client.post(f"{BASE}/credit-suggestions/{confirmed.id}/revoke", json={"reason": "appeal upheld"})
        assert resp.status_code == 200
        body = resp.json()
        assert (body["status"], body["revokeReason"], body["revokedByUserId"]) == ("revoked", "appeal upheld", str(admin.id))
        assert (await client.post(f"{BASE}/credit-suggestions/{confirmed.id}/revoke", json={"reason": "again"})).status_code == 409

    @pytest.mark.asyncio
    async def test_user_credit_counts(self, client, db, admin) -> None:
        author = User(email=f"{uuid.uuid4().hex[:8]}@cc.ncu.edu.tw", hashed_password="x", display_name="author", email_verified=True)
        course = Course(
            class_no=f"ADMC-{uuid.uuid4()}", subject_code="ADMC", section="A", teacher_key="", title="c", credit=3, course_type="ELECTIVE"
        )
        db.add_all([author, course])
        await db.flush()
        suggestions = []
        for status in ("suggested", "suggested", "suggested", "rejected", "revoked"):
            review = Review(course_id=course.id, user_id=author.id, semester="114-1", content="t", moderation_status="collapsed")
            db.add(review)
            await db.flush()
            suggestion = CreditAdjustmentSuggestion(
                user_id=author.id, review_id=review.id, review_version=1, reason_codes=["x"], status=status
            )
            db.add(suggestion)
            suggestions.append(suggestion)
        await db.commit()
        for suggestion in suggestions[:2]:
            assert (await client.post(f"{BASE}/credit-suggestions/{suggestion.id}/confirm")).status_code == 200
        resp = await client.get(f"{BASE}/users/{author.id}/credit")
        assert resp.status_code == 200
        # Credit score starts at 100 and loses 20 per confirmed penalty; no points were granted.
        assert resp.json() == {"confirmedPenalties": 2, "suggestedPenalties": 1, "creditScore": 60, "pointsBalance": 0}
        assert (await client.get(f"{BASE}/users/{uuid.uuid4()}/credit")).status_code == 404
