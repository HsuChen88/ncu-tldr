import uuid
from collections.abc import Callable

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.course import Course


@pytest.mark.asyncio
async def test_list_reviews_empty(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/courses/1/reviews")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_create_review_unauthenticated(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/courses/1/reviews",
        json={
            "content": "Great course",
            "ratings": {"gain": 4, "highScore": 3, "easiness": 5, "teacherStyle": 4},
        },
    )
    assert resp.status_code in (401, 403)


@pytest.mark.asyncio
async def test_create_review_requires_auth(client: AsyncClient) -> None:
    """Unauthenticated requests are rejected before any DB work."""
    resp = await client.post(
        "/api/v1/courses/1/reviews",
        json={
            "title": "Good",
            "content": "Test",
            "ratings": {"gain": 4, "highScore": 4, "easiness": 3, "teacherStyle": 5},
        },
    )
    assert resp.status_code in (401, 403)


@pytest.mark.asyncio
async def test_list_reviews_invalid_course_returns_empty(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/courses/99999/reviews")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_create_review_authenticated(client: AsyncClient, verification_token: Callable[[], str]) -> None:
    """Authenticated users can attempt to create reviews (auth is accepted)."""
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "100000099@cc.ncu.edu.tw",
            "password": "pass123",
            "displayName": "Review Author",
        },
    )

    # Verify email → cookies are set on the client automatically
    await client.get("/api/v1/auth/verify-email", params={"token": verification_token()})

    empty_resp = await client.post(
        "/api/v1/courses/99999/reviews",
        json={"semester": "114-1"},
    )
    assert empty_resp.status_code == 422

    # httpx AsyncClient auto-sends cookies set by the previous response
    resp = await client.post(
        "/api/v1/courses/99999/reviews",
        json={
            "title": "Good course",
            "content": "Really enjoyed this course",
            "ratings": {"gain": 4, "highScore": 4, "easiness": 3, "teacherStyle": 5},
        },
    )
    # Auth should pass (no 401/403). May get 404/422/500 if course doesn't exist.
    assert resp.status_code not in (401, 403), f"Expected auth to pass, got {resp.status_code}: {resp.text}"


@pytest.mark.asyncio
async def test_review_title_uses_current_course_name_in_all_reads(
    client: AsyncClient, db: AsyncSession, verification_token: Callable[[], str]
) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "100000098@cc.ncu.edu.tw", "password": "pass123", "displayName": "Review Author"},
    )
    await client.get("/api/v1/auth/verify-email", params={"token": verification_token()})

    course = Course(
        class_no=f"REVIEW-{uuid.uuid4()}",
        subject_code="REVIEW",
        section="A",
        teacher_key="",
        title="原課名",
        credit=3,
        course_type="ELECTIVE",
    )
    db.add(course)
    await db.commit()

    created = await client.post(
        f"/api/v1/courses/{course.id}/reviews",
        json={"semester": "114-1", "title": "不應儲存", "content": "有幫助"},
    )
    assert created.status_code == 201
    assert created.json()["title"] == "[114-1] 原課名"

    course.title = "新課名"
    await db.commit()

    listed = await client.get(f"/api/v1/courses/{course.id}/reviews")
    mine = await client.get("/api/v1/auth/me/reviews")
    assert listed.json()[0]["title"] == "[114-1] 新課名"
    assert mine.json()[0]["title"] == "[114-1] 新課名"
    assert mine.json()[0]["courseName"] == "新課名"
