import uuid
from collections.abc import Callable
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.course import Course
from app.models.review import Review
from app.models.review_moderation_job import ReviewModerationJob
from app.services.review_moderation_service import MODERATION_TASK_NAME

TEXT = "老師講解清楚，作業量適中"


def _email() -> str:
    return f"{str(uuid.uuid4().int % 1_000_000_000).zfill(9)}@cc.ncu.edu.tw"


async def login_new_user(client: AsyncClient, verification_token: Callable[[], str]) -> None:
    resp = await client.post("/api/v1/auth/register", json={"email": _email(), "password": "pass123", "displayName": "mod tester"})
    assert resp.status_code == 200
    assert (await client.get("/api/v1/auth/verify-email", params={"token": verification_token()})).status_code == 200


@pytest_asyncio.fixture
async def course(db: AsyncSession) -> Course:
    course = Course(
        class_no=f"MODAPI-{uuid.uuid4()}",
        subject_code="MODAPI",
        section="A",
        teacher_key="",
        title="Moderation API course",
        credit=3,
        course_type="ELECTIVE",
    )
    db.add(course)
    await db.commit()
    db.expunge(course)  # keep loaded attributes readable after later expire/rollback
    return course


def _ai_enqueues(fake_arq: AsyncMock) -> list:
    return [c for c in fake_arq.enqueue_job.await_args_list if c.args and c.args[0] == MODERATION_TASK_NAME]


async def _review(db: AsyncSession, review_id: int) -> Review:
    result = await db.execute(select(Review).where(Review.id == review_id).execution_options(populate_existing=True))
    return result.scalar_one()


async def _jobs(db: AsyncSession, review_id: int) -> list[ReviewModerationJob]:
    db.expire_all()
    result = await db.execute(
        select(ReviewModerationJob).where(ReviewModerationJob.review_id == review_id).order_by(ReviewModerationJob.id)
    )
    return list(result.scalars().all())


class TestCreate:
    @pytest.mark.asyncio
    async def test_text_review_is_pending_and_enqueued(self, client, db, fake_arq, verification_token, course) -> None:
        await login_new_user(client, verification_token)
        resp = await client.post(f"/api/v1/courses/{course.id}/reviews", json={"semester": "114-1", "content": TEXT})
        assert resp.status_code == 201
        body = resp.json()
        assert body["isCollapsed"] is False
        assert body["isUnderReview"] is False
        review = await _review(db, body["id"])
        assert review.moderation_status == "pending"
        (job,) = await _jobs(db, review.id)
        assert job.status == "pending"
        assert job.enqueued_at is not None
        (call,) = _ai_enqueues(fake_arq)
        assert call.args == (MODERATION_TASK_NAME, job.id)
        assert call.kwargs["_queue_name"] == get_settings().ai_arq_queue_name
        assert call.kwargs["_defer_by"] is None

    @pytest.mark.asyncio
    async def test_rating_only_review_needs_no_moderation(self, client, db, fake_arq, verification_token, course) -> None:
        await login_new_user(client, verification_token)
        resp = await client.post(f"/api/v1/courses/{course.id}/reviews", json={"semester": "114-1", "ratings": {"gain": 4}})
        assert resp.status_code == 201
        review = await _review(db, resp.json()["id"])
        assert review.moderation_status == "not_required"
        assert review.moderated_version == review.version
        assert await _jobs(db, review.id) == []
        assert _ai_enqueues(fake_arq) == []

    @pytest.mark.asyncio
    async def test_enqueue_failure_still_creates_review(self, client, db, fake_arq, verification_token, course) -> None:
        await login_new_user(client, verification_token)
        fake_arq.enqueue_job.side_effect = RuntimeError("redis down")
        resp = await client.post(f"/api/v1/courses/{course.id}/reviews", json={"semester": "114-1", "content": TEXT})
        assert resp.status_code == 201
        assert resp.json()["content"] == TEXT
        (job,) = await _jobs(db, resp.json()["id"])
        assert job.status == "pending"
        assert job.enqueued_at is None


class TestUpdate:
    async def _create(self, client, course, **body) -> dict:
        resp = await client.post(f"/api/v1/courses/{course.id}/reviews", json={"semester": "114-1", **body})
        assert resp.status_code == 201
        return resp.json()

    @pytest.mark.asyncio
    async def test_edit_bumps_version_supersedes_and_debounces(self, client, db, fake_arq, verification_token, course) -> None:
        await login_new_user(client, verification_token)
        created = await self._create(client, course, content=TEXT)
        fake_arq.enqueue_job.reset_mock()
        resp = await client.patch(f"/api/v1/courses/{course.id}/reviews/{created['id']}", json={"content": "改寫後的內容，更完整"})
        assert resp.status_code == 200
        assert resp.json()["content"] == "改寫後的內容，更完整"
        review = await _review(db, created["id"])
        assert review.version == 2
        assert review.moderation_status == "pending"
        first, second = await _jobs(db, review.id)
        assert (first.review_version, first.status) == (1, "superseded")
        assert (second.review_version, second.status) == (2, "pending")
        (call,) = _ai_enqueues(fake_arq)
        assert call.args == (MODERATION_TASK_NAME, second.id)
        assert call.kwargs["_defer_by"] == get_settings().review_moderation_debounce_seconds

    @pytest.mark.asyncio
    async def test_edit_of_collapsed_review_stays_collapsed(self, client, db, verification_token, course) -> None:
        await login_new_user(client, verification_token)
        created = await self._create(client, course, content=TEXT)
        review = await _review(db, created["id"])
        review.moderation_status = "collapsed"
        await db.commit()
        resp = await client.patch(f"/api/v1/courses/{course.id}/reviews/{created['id']}", json={"content": "新的內容"})
        assert resp.status_code == 200
        assert resp.json()["isCollapsed"] is True
        assert (await _review(db, created["id"])).moderation_status == "collapsed"
        assert len(await _jobs(db, created["id"])) == 2

    @pytest.mark.asyncio
    async def test_no_op_edit_does_not_bump(self, client, db, fake_arq, verification_token, course) -> None:
        await login_new_user(client, verification_token)
        created = await self._create(client, course, content=TEXT, ratings={"gain": 4})
        fake_arq.enqueue_job.reset_mock()
        resp = await client.patch(
            f"/api/v1/courses/{course.id}/reviews/{created['id']}",
            json={"content": TEXT, "semester": "114-1", "ratings": {"gain": 4}},
        )
        assert resp.status_code == 200
        assert (await _review(db, created["id"])).version == 1
        assert len(await _jobs(db, created["id"])) == 1
        assert _ai_enqueues(fake_arq) == []
        empty = await client.patch(f"/api/v1/courses/{course.id}/reviews/{created['id']}", json={})
        assert empty.status_code == 200
        assert (await _review(db, created["id"])).version == 1

    @pytest.mark.asyncio
    async def test_other_user_gets_404(self, client, verification_token, course) -> None:
        await login_new_user(client, verification_token)
        created = await self._create(client, course, content=TEXT)
        await login_new_user(client, verification_token)
        resp = await client.patch(f"/api/v1/courses/{course.id}/reviews/{created['id']}", json={"content": "hijack"})
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_deleted_and_wrong_course_get_404(self, client, verification_token, course, db) -> None:
        await login_new_user(client, verification_token)
        created = await self._create(client, course, content=TEXT)
        wrong = await client.patch(f"/api/v1/courses/{course.id + 100000}/reviews/{created['id']}", json={"content": "x"})
        assert wrong.status_code == 404
        assert (await client.delete(f"/api/v1/courses/{course.id}/reviews/{created['id']}")).status_code == 204
        resp = await client.patch(f"/api/v1/courses/{course.id}/reviews/{created['id']}", json={"content": "x"})
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_clearing_text_becomes_not_required(self, client, db, fake_arq, verification_token, course) -> None:
        await login_new_user(client, verification_token)
        created = await self._create(client, course, content=TEXT, ratings={"gain": 3})
        fake_arq.enqueue_job.reset_mock()
        resp = await client.patch(f"/api/v1/courses/{course.id}/reviews/{created['id']}", json={"content": None})
        assert resp.status_code == 200
        assert resp.json()["content"] is None
        review = await _review(db, created["id"])
        assert (review.version, review.moderation_status, review.moderated_version) == (2, "not_required", 2)
        assert _ai_enqueues(fake_arq) == []
        assert [j.status for j in await _jobs(db, review.id)] == ["superseded"]

    @pytest.mark.asyncio
    async def test_clearing_last_field_is_rejected(self, client, db, verification_token, course) -> None:
        await login_new_user(client, verification_token)
        created = await self._create(client, course, content=TEXT)
        resp = await client.patch(f"/api/v1/courses/{course.id}/reviews/{created['id']}", json={"content": None})
        assert resp.status_code == 422
        assert (await _review(db, created["id"])).version == 1

    @pytest.mark.asyncio
    async def test_rating_only_edit_keeps_version_and_status(self, client, db, fake_arq, verification_token, course) -> None:
        await login_new_user(client, verification_token)
        created = await self._create(client, course, content=TEXT, ratings={"gain": 3})
        review = await _review(db, created["id"])
        review.moderation_status = "accepted"
        review.moderated_version = review.version
        await db.commit()
        fake_arq.enqueue_job.reset_mock()
        resp = await client.patch(f"/api/v1/courses/{course.id}/reviews/{created['id']}", json={"ratings": {"gain": 5}, "weeklyHours": 6})
        assert resp.status_code == 200
        review = await _review(db, created["id"])
        assert (review.gain, review.weekly_hours, review.version, review.moderation_status) == (5, 6, 1, "accepted")
        assert len(await _jobs(db, created["id"])) == 1
        assert _ai_enqueues(fake_arq) == []

    @pytest.mark.asyncio
    async def test_semester_edit_triggers_re_review(self, client, db, fake_arq, verification_token, course) -> None:
        await login_new_user(client, verification_token)
        created = await self._create(client, course, content=TEXT)
        fake_arq.enqueue_job.reset_mock()
        resp = await client.patch(f"/api/v1/courses/{course.id}/reviews/{created['id']}", json={"semester": "113-2"})
        assert resp.status_code == 200
        assert (await _review(db, created["id"])).version == 2
        assert len(_ai_enqueues(fake_arq)) == 1

    @pytest.mark.asyncio
    async def test_rating_clear_and_omit(self, client, db, verification_token, course) -> None:
        await login_new_user(client, verification_token)
        created = await self._create(client, course, content=TEXT, ratings={"gain": 3, "easiness": 4})
        resp = await client.patch(f"/api/v1/courses/{course.id}/reviews/{created['id']}", json={"ratings": {"gain": None}})
        assert resp.status_code == 200
        review = await _review(db, created["id"])
        assert (review.gain, review.easiness) == (None, 4)

    @pytest.mark.asyncio
    async def test_semester_null_is_rejected(self, client, verification_token, course) -> None:
        await login_new_user(client, verification_token)
        created = await self._create(client, course, content=TEXT)
        resp = await client.patch(f"/api/v1/courses/{course.id}/reviews/{created['id']}", json={"semester": None})
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_unauthenticated(self, client, course) -> None:
        resp = await client.patch(f"/api/v1/courses/{course.id}/reviews/1", json={"content": "x"})
        assert resp.status_code in (401, 403)


class TestReadSurface:
    @pytest.mark.asyncio
    async def test_flags_in_public_and_my_lists(self, client, db, verification_token, course) -> None:
        await login_new_user(client, verification_token)
        ids = {}
        for status in ("collapsed", "needs_review", "accepted"):
            resp = await client.post(f"/api/v1/courses/{course.id}/reviews", json={"semester": "114-1", "content": f"{TEXT}-{status}"})
            ids[status] = resp.json()["id"]
            review = await _review(db, ids[status])
            review.moderation_status = status
            await db.commit()

        listed = {r["id"]: r for r in (await client.get(f"/api/v1/courses/{course.id}/reviews")).json()}
        assert listed[ids["collapsed"]]["isCollapsed"] is True
        assert listed[ids["collapsed"]]["isUnderReview"] is False
        assert listed[ids["needs_review"]]["isUnderReview"] is True
        assert listed[ids["needs_review"]]["isCollapsed"] is False
        assert listed[ids["accepted"]]["isCollapsed"] is False

        mine = {r["id"]: r for r in (await client.get("/api/v1/auth/me/reviews")).json()}
        assert {k: mine[v]["moderationStatus"] for k, v in ids.items()} == {k: k for k in ids}
        assert mine[ids["collapsed"]]["isCollapsed"] is True
