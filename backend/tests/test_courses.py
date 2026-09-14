from collections.abc import Callable

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.course import Course


@pytest.mark.asyncio
async def test_list_courses_empty(client: AsyncClient) -> None:
    response = await client.get("/api/v1/courses")
    assert response.status_code == 200
    payload = response.json()
    assert isinstance(payload, list)


@pytest.mark.asyncio
async def test_get_course_pairs(client: AsyncClient) -> None:
    response = await client.get("/api/v1/courses/pairs")
    assert response.status_code == 200
    payload = response.json()
    assert "pairs" in payload
    assert isinstance(payload["pairs"], list)


@pytest.mark.asyncio
async def test_get_course_not_found(client: AsyncClient) -> None:
    response = await client.get("/api/v1/courses/99999")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_list_courses_with_query(client: AsyncClient) -> None:
    response = await client.get("/api/v1/courses", params={"q": "nonexistent_xyz"})
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_course_summary_is_visible_only_to_members(
    client: AsyncClient, db: AsyncSession, verification_token: Callable[[], str]
) -> None:
    course = Course(
        class_no="GUEST-001",
        subject_code="GUEST",
        section="001",
        teacher_key="",
        title="Guest Access Course",
        credit=3,
        course_type="REQUIRED",
        latest_external_id=900301,
    )
    db.add(course)
    await db.commit()
    await db.refresh(course)

    await client.post(
        "/api/v1/auth/register",
        json={"email": "100000302@cc.ncu.edu.tw", "password": "pass123", "displayName": "Course Tester"},
    )
    await client.get("/api/v1/auth/verify-email", params={"token": verification_token()})
    review = await client.post(
        f"/api/v1/courses/{course.id}/reviews",
        json={
            "semester": "114-1",
            "title": "Test Review",
            "content": "Test content",
            "ratings": {"gain": 4, "highScore": 4, "easiness": 3, "teacherStyle": 5},
        },
    )
    assert review.status_code == 201

    member_response = await client.get(f"/api/v1/courses/{course.id}")
    assert member_response.status_code == 200
    assert member_response.json()["summary"]["reviewCount"] == 1
    assert member_response.json()["reviewCount"] == 1

    client.cookies.clear()
    guest_response = await client.get(f"/api/v1/courses/{course.id}")
    assert guest_response.status_code == 200
    assert guest_response.json()["name"] == "Guest Access Course"
    assert guest_response.json()["summary"] is None
    assert guest_response.json()["reviewCount"] == 1

    comments_response = await client.get(f"/api/v1/courses/{course.id}/comments")
    assert comments_response.status_code == 401
