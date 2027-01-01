"""Admin console read API for course sync runs."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.services.course_sync_admin_service import sync_health

_URL = "/api/v1/admin/course-sync/runs"


async def _login_as_admin(client: AsyncClient, db: AsyncSession, verification_token: Callable[[], str]) -> None:
    email = f"{str(uuid4().int % 1_000_000_000).zfill(9)}@cc.ncu.edu.tw"
    resp = await client.post("/api/v1/auth/register", json={"email": email, "password": "pass123", "displayName": f"U-{email[:9]}"})
    assert resp.status_code == 200
    assert (await client.get("/api/v1/auth/verify-email", params={"token": verification_token()})).status_code == 200
    await db.execute(text("UPDATE users SET is_admin = true WHERE email = :email"), {"email": email})
    await db.commit()


@pytest.fixture
async def runs(db: AsyncSession):
    await db.execute(text("DELETE FROM course_sync_runs"))
    await db.execute(
        text(
            "INSERT INTO course_sync_runs (stage, trigger, status, semester, affected, error_message, started_at, finished_at)"
            " VALUES"
            " ('import', 'scheduled', 'succeeded', '115-1', '{\"courses\": 3}'::jsonb, NULL,"
            "  now() - interval '2 days', now() - interval '2 days'),"
            " ('fetch', 'scheduled', 'failed', NULL, '{}'::jsonb, 'ETIMEDOUT', now() - interval '1 day', now() - interval '1 day')"
        )
    )
    await db.commit()
    yield
    await db.execute(text("DELETE FROM course_sync_runs"))
    await db.commit()


class TestAccess:
    @pytest.mark.asyncio
    async def test_guest_is_unauthorized(self, client: AsyncClient):
        assert (await client.get(_URL)).status_code == 401

    @pytest.mark.asyncio
    async def test_non_admin_is_forbidden(self, client: AsyncClient, verification_token: Callable[[], str]):
        email = f"{str(uuid4().int % 1_000_000_000).zfill(9)}@cc.ncu.edu.tw"
        await client.post("/api/v1/auth/register", json={"email": email, "password": "pass123", "displayName": f"U-{email[:9]}"})
        await client.get("/api/v1/auth/verify-email", params={"token": verification_token()})
        assert (await client.get(_URL)).status_code == 403


class TestListRuns:
    @pytest.mark.asyncio
    async def test_runs_are_listed_newest_first_with_health(
        self, client: AsyncClient, db: AsyncSession, verification_token: Callable[[], str], runs
    ):
        await _login_as_admin(client, db, verification_token)

        resp = await client.get(_URL)

        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 2
        assert [r["stage"] for r in body["items"]] == ["fetch", "import"]
        assert body["items"][0]["errorMessage"] == "ETIMEDOUT"
        assert body["items"][1]["affected"] == {"courses": 3}
        # The failed fetch does not count as the last success.
        last_success = datetime.fromisoformat(body["health"]["lastSuccessAt"])
        assert datetime.now(UTC) - last_success > timedelta(hours=47)
        assert body["health"]["seasonMonths"] == [1, 2, 5, 9, 12]

    @pytest.mark.asyncio
    async def test_limit_and_offset_page_the_list(self, client: AsyncClient, db: AsyncSession, verification_token: Callable[[], str], runs):
        await _login_as_admin(client, db, verification_token)

        body = (await client.get(_URL, params={"limit": 1, "offset": 1})).json()

        assert body["total"] == 2
        assert [r["stage"] for r in body["items"]] == ["import"]


class TestHealth:
    settings = get_settings().model_copy(update={"course_sync_months": "1,2,5,9,12", "course_sync_overdue_hours": 36})

    def test_a_recent_success_in_season_is_not_overdue(self):
        now = datetime(2027, 2, 10, 4, tzinfo=UTC)
        health = sync_health(now - timedelta(hours=20), now=now, settings=self.settings)
        assert health.in_season and not health.overdue

    def test_an_old_success_in_season_is_overdue(self):
        now = datetime(2027, 2, 10, 4, tzinfo=UTC)
        assert sync_health(now - timedelta(hours=40), now=now, settings=self.settings).overdue

    def test_no_success_at_all_in_season_is_overdue(self):
        assert sync_health(None, now=datetime(2027, 9, 1, 4, tzinfo=UTC), settings=self.settings).overdue

    def test_out_of_season_is_never_overdue(self):
        now = datetime(2027, 3, 10, 4, tzinfo=UTC)
        health = sync_health(now - timedelta(days=30), now=now, settings=self.settings)
        assert not health.in_season and not health.overdue

    def test_the_season_follows_campus_time(self):
        # 2027-02-28 17:00 UTC is already March 1st in Taipei, outside the season.
        assert not sync_health(None, now=datetime(2027, 2, 28, 17, tzinfo=UTC), settings=self.settings).in_season
        # 2026-12-31 17:00 UTC is already January 1st in Taipei, still inside it.
        assert sync_health(None, now=datetime(2026, 12, 31, 17, tzinfo=UTC), settings=self.settings).in_season
