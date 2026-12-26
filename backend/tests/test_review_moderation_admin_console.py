"""Stats and per-review history endpoints of the admin moderation console."""

import uuid
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.credit_adjustment_suggestion import CreditAdjustmentSuggestion
from app.models.review_moderation_action import ReviewModerationAction
from app.models.review_moderation_job import ReviewModerationJob
from tests.conftest import _login
from tests.test_review_moderation_admin import BASE, _review

TAIPEI = timezone(timedelta(hours=8))


def _job(review_id: int, version: int = 1, **kw) -> ReviewModerationJob:
    return ReviewModerationJob(
        review_id=review_id, review_version=version, idempotency_key=f"console:{review_id}:{version}:{uuid.uuid4().hex}", **kw
    )


def _taipei_noon(days_ago: int) -> datetime:
    day = datetime.now(TAIPEI).date() - timedelta(days=days_ago)
    return datetime(day.year, day.month, day.day, 12, tzinfo=TAIPEI)


class TestStats:
    @pytest.mark.asyncio
    async def test_non_admin_forbidden(self, client, verification_token) -> None:
        await _login(client, verification_token)
        assert (await client.get(f"{BASE}/review-moderation/stats")).status_code == 403
        assert (await client.get(f"{BASE}/review-moderation/1/history")).status_code == 403

    @pytest.mark.asyncio
    async def test_days_bounds(self, client, admin) -> None:
        assert (await client.get(f"{BASE}/review-moderation/stats", params={"days": 0})).status_code == 422
        assert (await client.get(f"{BASE}/review-moderation/stats", params={"days": 91})).status_code == 422
        assert (await client.get(f"{BASE}/review-moderation/stats", params={"days": 90})).status_code == 200
        body = (await client.get(f"{BASE}/review-moderation/stats")).json()
        assert body["days"] == 14
        assert len(body["daily"]) == 14

    @pytest.mark.asyncio
    async def test_empty_window_shape(self, client, admin) -> None:
        body = (await client.get(f"{BASE}/review-moderation/stats", params={"days": 3})).json()
        assert set(body) == {
            "days",
            "reviewStatusCounts",
            "jobStatusCounts",
            "creditSuggestionCounts",
            "window",
            "totals",
            "daily",
            "errorCodes",
            "versions",
        }
        assert set(body["reviewStatusCounts"]) == {"pending", "accepted", "collapsed", "needsReview", "notRequired"}
        assert body["window"]["avgDurationMs"] is None or isinstance(body["window"]["avgDurationMs"], float)
        today = datetime.now(TAIPEI).date()
        assert [d["date"] for d in body["daily"]] == [(today - timedelta(days=n)).isoformat() for n in (2, 1, 0)]

    @pytest.mark.asyncio
    async def test_aggregates(self, client, db: AsyncSession, admin, world) -> None:
        before = (await client.get(f"{BASE}/review-moderation/stats", params={"days": 7})).json()

        r1 = await _review(db, world, "needs_review")
        r2 = await _review(db, world, "collapsed")
        r3 = await _review(db, world, "accepted")
        deleted = await _review(db, world, "needs_review")
        deleted.is_deleted = True
        v = {"model_version": "jev-t", "rule_version": "r1", "question_set_version": "q1"}
        db.add_all(
            [
                # today: accepted success, retried once, cost
                _job(
                    r3.id,
                    status="succeeded",
                    outcome="accepted",
                    attempts=2,
                    duration_ms=1000,
                    prompt_tokens=100,
                    completion_tokens=20,
                    estimated_cost_usd=Decimal("0.010000"),
                    finished_at=_taipei_noon(0),
                    **v,
                ),
                # 2 days ago: collapsed success
                _job(
                    r2.id,
                    status="succeeded",
                    outcome="collapsed",
                    attempts=1,
                    duration_ms=3000,
                    prompt_tokens=50,
                    completion_tokens=10,
                    estimated_cost_usd=Decimal("0.005000"),
                    finished_at=_taipei_noon(2),
                    **v,
                ),
                # 2 days ago: needs_review success
                _job(r1.id, status="succeeded", outcome="needs_review", attempts=1, duration_ms=2000, finished_at=_taipei_noon(2), **v),
                # yesterday: failure with error code
                _job(r1.id, 2, status="failed", attempts=3, error_code="jev_timeout", finished_at=_taipei_noon(1)),
                _job(r2.id, 2, status="failed", attempts=3, error_code="jev_timeout", finished_at=_taipei_noon(1)),
                _job(r3.id, 2, status="failed", attempts=3, error_code="jev_bad_json", finished_at=_taipei_noon(1)),
                # outside the 7 day window
                _job(
                    r3.id,
                    3,
                    status="succeeded",
                    outcome="accepted",
                    attempts=1,
                    duration_ms=9000,
                    prompt_tokens=1000,
                    estimated_cost_usd=Decimal("1.000000"),
                    finished_at=_taipei_noon(30),
                    **v,
                ),
                # unfinished jobs only count in jobStatusCounts
                _job(r1.id, 4, status="pending"),
                _job(r1.id, 5, status="running"),
                _job(r1.id, 6, status="superseded"),
            ]
        )
        db.add_all(
            [
                ReviewModerationAction(
                    review_id=r1.id, review_version=1, actor_user_id=admin.id, from_status="needs_review", to_status="accepted"
                ),
                ReviewModerationAction(
                    review_id=r2.id,
                    review_version=1,
                    actor_user_id=admin.id,
                    from_status="collapsed",
                    to_status="accepted",
                    created_at=datetime.now(UTC) - timedelta(days=30),
                ),
                CreditAdjustmentSuggestion(
                    user_id=world["author_id"], review_id=r2.id, review_version=1, reason_codes=["x"], status="revoked"
                ),
            ]
        )
        await db.commit()

        body = (await client.get(f"{BASE}/review-moderation/stats", params={"days": 7})).json()

        def delta(path: tuple[str, ...]) -> float:
            a, b = body, before
            for k in path:
                a, b = a[k], b[k]
            return a - b

        # deleted review is excluded from review counts
        assert delta(("reviewStatusCounts", "needsReview")) == 1
        assert delta(("reviewStatusCounts", "collapsed")) == 1
        assert delta(("reviewStatusCounts", "accepted")) == 1
        assert delta(("jobStatusCounts", "succeeded")) == 4
        assert delta(("jobStatusCounts", "failed")) == 3
        assert delta(("jobStatusCounts", "pending")) == 1
        assert delta(("jobStatusCounts", "running")) == 1
        assert delta(("jobStatusCounts", "superseded")) == 1
        assert delta(("creditSuggestionCounts", "revoked")) == 1

        assert delta(("window", "jobsFinished")) == 6
        assert delta(("window", "succeeded")) == 3
        assert delta(("window", "failed")) == 3
        assert delta(("window", "retriedJobs")) == 4  # one retried success + three failed with 3 attempts
        assert delta(("window", "promptTokens")) == 150
        assert delta(("window", "completionTokens")) == 30
        assert delta(("window", "estimatedCostUsd")) == pytest.approx(0.015)
        assert delta(("window", "manualDecisions")) == 1
        assert delta(("totals", "jobsFinished")) == 7
        assert delta(("totals", "promptTokens")) == 1150
        assert delta(("totals", "estimatedCostUsd")) == pytest.approx(1.015)
        assert isinstance(body["window"]["estimatedCostUsd"], float)

        daily = {d["date"]: d for d in body["daily"]}
        assert len(body["daily"]) == 7
        today = datetime.now(TAIPEI).date()
        key = lambda n: (today - timedelta(days=n)).isoformat()  # noqa: E731
        b = {d["date"]: d for d in before["daily"]}
        assert daily[key(0)]["accepted"] - b[key(0)]["accepted"] == 1
        assert daily[key(0)]["estimatedCostUsd"] - b[key(0)]["estimatedCostUsd"] == pytest.approx(0.01)
        assert daily[key(1)]["failed"] - b[key(1)]["failed"] == 3
        assert daily[key(2)]["collapsed"] - b[key(2)]["collapsed"] == 1
        assert daily[key(2)]["needsReview"] - b[key(2)]["needsReview"] == 1
        assert daily[key(6)]["accepted"] == b[key(6)]["accepted"]  # untouched bucket stays zero-filled

        codes = {c["code"]: c["count"] for c in body["errorCodes"]}
        assert codes["jev_timeout"] == 2
        assert codes["jev_bad_json"] == 1
        counts = [c["count"] for c in body["errorCodes"]]
        assert counts == sorted(counts, reverse=True)
        version = next(x for x in body["versions"] if x["modelVersion"] == "jev-t")
        assert version["ruleVersion"] == "r1"
        assert version["questionSetVersion"] == "q1"
        assert version["count"] == 3  # window only; the 30-day-old job is excluded

    @pytest.mark.asyncio
    async def test_day_boundary_is_taipei(self, client, db, admin, world) -> None:
        review = await _review(db, world, "accepted")
        # 00:30 Taipei today is still "yesterday" in UTC, so naive UTC bucketing would misplace it.
        today = datetime.now(TAIPEI).date()
        early = datetime(today.year, today.month, today.day, 0, 30, tzinfo=TAIPEI)
        before = (await client.get(f"{BASE}/review-moderation/stats", params={"days": 2})).json()
        db.add(_job(review.id, status="succeeded", outcome="accepted", attempts=1, finished_at=early))
        await db.commit()
        after = (await client.get(f"{BASE}/review-moderation/stats", params={"days": 2})).json()
        assert after["daily"][1]["date"] == today.isoformat()
        assert after["daily"][1]["accepted"] - before["daily"][1]["accepted"] == 1
        assert after["daily"][0]["accepted"] == before["daily"][0]["accepted"]


class TestHistory:
    @pytest.mark.asyncio
    async def test_unknown_review_404(self, client, admin) -> None:
        assert (await client.get(f"{BASE}/review-moderation/99999999/history")).status_code == 404

    @pytest.mark.asyncio
    async def test_history_contents_and_order(self, client, db, admin, world) -> None:
        review = await _review(db, world, "collapsed", version=2)
        j1 = _job(review.id, 1, status="succeeded", outcome="accepted", attempts=1, model_version="jev-t")
        j2 = _job(review.id, 2, status="failed", attempts=3, error_code="jev_timeout")
        db.add_all([j1, j2])
        await db.flush()
        t0 = datetime.now(UTC) - timedelta(hours=2)
        a_old = ReviewModerationAction(
            review_id=review.id, review_version=1, job_id=j1.id, actor_user_id=admin.id, from_status="accepted", to_status="collapsed",
            note="first", created_at=t0,
        )  # fmt: skip
        a_new = ReviewModerationAction(
            review_id=review.id, review_version=2, actor_user_id=None, from_status="collapsed", to_status="accepted",
            note=None, created_at=t0 + timedelta(hours=1),
        )  # fmt: skip
        s_old = CreditAdjustmentSuggestion(
            user_id=world["author_id"], review_id=review.id, review_version=1, reason_codes=["a"], status="revoked", created_at=t0
        )
        s_new = CreditAdjustmentSuggestion(
            user_id=world["author_id"], review_id=review.id, review_version=2, reason_codes=["b"], status="suggested",
            created_at=t0 + timedelta(hours=1),
        )  # fmt: skip
        db.add_all([a_old, a_new, s_old, s_new])
        await db.commit()

        resp = await client.get(f"{BASE}/review-moderation/{review.id}/history")
        assert resp.status_code == 200
        body = resp.json()
        assert body["review"]["reviewId"] == review.id
        assert body["review"]["courseTitle"] == "Admin course"
        assert body["review"]["latestJob"]["id"] == j2.id
        assert [j["id"] for j in body["jobs"]] == [j2.id, j1.id]
        assert body["jobs"][0]["errorCode"] == "jev_timeout"
        assert [a["id"] for a in body["actions"]] == [a_new.id, a_old.id]
        old = body["actions"][1]
        assert old["actorUserId"] == str(admin.id)
        assert old["actorDisplayName"] == "adm"
        assert old["jobId"] == j1.id
        assert (old["fromStatus"], old["toStatus"], old["note"]) == ("accepted", "collapsed", "first")
        assert body["actions"][0]["actorDisplayName"] is None
        assert [s["id"] for s in body["creditSuggestions"]] == [s_new.id, s_old.id]
        assert body["creditSuggestions"][0]["courseTitle"] == "Admin course"

    @pytest.mark.asyncio
    async def test_deleted_review_still_returned(self, client, db, admin, world) -> None:
        review = await _review(db, world, "needs_review")
        review.is_deleted = True
        await db.commit()
        body = (await client.get(f"{BASE}/review-moderation/{review.id}/history")).json()
        assert body["review"]["status"] == "needs_review"
        assert body["jobs"] == []
        assert body["review"]["latestJob"] is None
