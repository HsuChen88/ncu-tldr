from collections.abc import Callable
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.error_report import ErrorReport


def _student_email() -> str:
    student_id = str(uuid4().int % 1_000_000_000).zfill(9)
    return f"{student_id}@cc.ncu.edu.tw"


async def _register_and_verify(client: AsyncClient, verification_token: Callable[[], str]) -> str:
    email = _student_email()
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "pass123", "displayName": f"User-{email[:9]}"},
    )
    assert resp.status_code == 200

    verify_resp = await client.get("/api/v1/auth/verify-email", params={"token": verification_token()})
    assert verify_resp.status_code == 200
    return email


async def _promote_to_admin(db: AsyncSession, email: str) -> None:
    await db.execute(text("UPDATE users SET is_admin = true WHERE email = :email"), {"email": email})
    await db.commit()


@pytest.fixture
def boom_route():
    """Temporary route that raises, so the global handler can be exercised end to end."""
    from main import app

    path = "/api/v1/__test_boom"

    async def boom():
        raise RuntimeError("kaboom")

    app.add_api_route(path, boom, methods=["GET"])
    yield path
    app.router.routes = [r for r in app.router.routes if getattr(r, "path", None) != path]


class TestSubmitErrorReport:
    @pytest.mark.asyncio
    async def test_guest_can_submit(self, client: AsyncClient, db: AsyncSession):
        resp = await client.post(
            "/api/v1/error-reports",
            json={
                "message": "TypeError: boom",
                "stack": "at Foo\nat Bar",
                "userDescription": "按下送出就壞了",
                "route": "/course/1",
                "apiPath": "POST /api/v1/courses/1/reviews",
                "httpStatus": 500,
            },
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["errorId"]

        report = await db.scalar(select(ErrorReport).where(ErrorReport.id == body["id"]))
        assert report is not None
        assert report.source == "user"
        assert report.status == "new"
        assert report.user_id is None
        assert report.user_description == "按下送出就壞了"
        assert report.http_status == 500

    @pytest.mark.asyncio
    async def test_keeps_the_error_id_supplied_by_the_client(
        self,
        client: AsyncClient,
        db: AsyncSession,
    ):
        resp = await client.post(
            "/api/v1/error-reports",
            json={"message": "server exploded", "errorId": "correlate-me"},
        )
        assert resp.status_code == 201
        assert resp.json()["errorId"] == "correlate-me"

        report = await db.scalar(select(ErrorReport).where(ErrorReport.error_id == "correlate-me"))
        assert report is not None

    @pytest.mark.asyncio
    async def test_records_the_reporter_when_logged_in(
        self,
        client: AsyncClient,
        db: AsyncSession,
        verification_token: Callable[[], str],
    ):
        await _register_and_verify(client, verification_token)

        resp = await client.post("/api/v1/error-reports", json={"message": "boom"})
        assert resp.status_code == 201

        report = await db.scalar(select(ErrorReport).where(ErrorReport.id == resp.json()["id"]))
        assert report is not None
        assert report.user_id is not None

    @pytest.mark.asyncio
    async def test_rejects_an_empty_message(self, client: AsyncClient):
        resp = await client.post("/api/v1/error-reports", json={"message": ""})
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_rejects_an_oversized_description(self, client: AsyncClient):
        resp = await client.post(
            "/api/v1/error-reports",
            json={"message": "boom", "userDescription": "x" * 1001},
        )
        assert resp.status_code == 422


class TestAdminErrorReports:
    @pytest.mark.asyncio
    async def test_guest_is_unauthorized(self, client: AsyncClient):
        resp = await client.get("/api/v1/admin/error-reports")
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_non_admin_is_forbidden(
        self,
        client: AsyncClient,
        verification_token: Callable[[], str],
    ):
        await _register_and_verify(client, verification_token)

        resp = await client.get("/api/v1/admin/error-reports")
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_admin_lists_and_filters_reports(
        self,
        client: AsyncClient,
        db: AsyncSession,
        verification_token: Callable[[], str],
    ):
        await client.post("/api/v1/error-reports", json={"message": "listed report"})

        email = await _register_and_verify(client, verification_token)
        await _promote_to_admin(db, email)

        resp = await client.get("/api/v1/admin/error-reports", params={"source": "user"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] >= 1
        assert all(item["source"] == "user" for item in body["items"])
        assert any(item["message"] == "listed report" for item in body["items"])

        empty = await client.get("/api/v1/admin/error-reports", params={"status": "resolved"})
        assert empty.status_code == 200
        assert all(item["status"] == "resolved" for item in empty.json()["items"])

    @pytest.mark.asyncio
    async def test_admin_updates_status_and_note(
        self,
        client: AsyncClient,
        db: AsyncSession,
        verification_token: Callable[[], str],
    ):
        created = await client.post("/api/v1/error-reports", json={"message": "needs triage"})
        report_id = created.json()["id"]

        email = await _register_and_verify(client, verification_token)
        await _promote_to_admin(db, email)

        resp = await client.patch(
            f"/api/v1/admin/error-reports/{report_id}",
            json={"status": "resolved", "adminNote": "已修正"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "resolved"
        assert body["adminNote"] == "已修正"
        assert body["resolvedAt"] is not None

    @pytest.mark.asyncio
    async def test_admin_gets_404_for_an_unknown_report(
        self,
        client: AsyncClient,
        db: AsyncSession,
        verification_token: Callable[[], str],
    ):
        email = await _register_and_verify(client, verification_token)
        await _promote_to_admin(db, email)

        resp = await client.get(f"/api/v1/admin/error-reports/{uuid4()}")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_stats_are_grouped_by_status(
        self,
        client: AsyncClient,
        db: AsyncSession,
        verification_token: Callable[[], str],
    ):
        await client.post("/api/v1/error-reports", json={"message": "counted"})

        email = await _register_and_verify(client, verification_token)
        await _promote_to_admin(db, email)

        resp = await client.get("/api/v1/admin/error-reports/stats")
        assert resp.status_code == 200
        assert resp.json().get("new", 0) >= 1


class TestGlobalExceptionHandler:
    @pytest.mark.asyncio
    async def test_unhandled_exception_returns_an_error_id_and_is_recorded(
        self,
        client: AsyncClient,
        db: AsyncSession,
        engine,
        boom_route: str,
        monkeypatch: pytest.MonkeyPatch,
    ):
        # The handler deliberately opens its own session; point it at the test database.
        monkeypatch.setattr(
            "app.core.exception_handlers.async_session",
            async_sessionmaker(engine, expire_on_commit=False),
        )

        resp = await client.get(boom_route)
        assert resp.status_code == 500
        body = resp.json()
        error_id = body["errorId"]
        assert error_id
        # The internal message must never reach the browser.
        assert "kaboom" not in body["detail"]

        report = await db.scalar(select(ErrorReport).where(ErrorReport.error_id == error_id))
        assert report is not None
        assert report.source == "server"
        assert report.http_status == 500
        assert "kaboom" in report.message
        assert report.stack is not None
        assert report.api_path == f"GET {boom_route}"

    @pytest.mark.asyncio
    async def test_client_errors_keep_their_detail_and_are_not_recorded(
        self,
        client: AsyncClient,
        db: AsyncSession,
    ):
        before = await db.scalar(select(ErrorReport.id).where(ErrorReport.source == "server"))

        resp = await client.get("/api/v1/admin/error-reports")
        assert resp.status_code == 401
        assert resp.json()["detail"] == "Not authenticated"

        after = await db.scalar(select(ErrorReport.id).where(ErrorReport.source == "server"))
        assert after == before
