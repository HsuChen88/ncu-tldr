import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.course import Course
from app.models.review import Review
from app.models.user import User
from app.repositories.course_repo import course_repo


async def _course_with_reviews(db: AsyncSession, gains_by_status: dict[str, int]) -> Course:
    course = Course(
        class_no=f"RATE-{uuid.uuid4()}",
        subject_code="RATE",
        section="A",
        teacher_key="",
        title="Rating course",
        credit=3,
        course_type="ELECTIVE",
    )
    user = User(email=f"{uuid.uuid4().hex[:8]}@cc.ncu.edu.tw", hashed_password="x", display_name="u", email_verified=True)
    db.add_all([course, user])
    await db.flush()
    for status, gain in gains_by_status.items():
        db.add(Review(course_id=course.id, user_id=user.id, semester="114-1", content="c", gain=gain, moderation_status=status))
    await db.flush()
    return course


@pytest.mark.asyncio
async def test_collapsed_reviews_are_excluded_from_averages_and_count(db: AsyncSession) -> None:
    course = await _course_with_reviews(db, {"pending": 5, "accepted": 4, "needs_review": 3, "not_required": 2, "collapsed": 1})
    ratings = await course_repo.get_avg_ratings(db, course.id)
    assert ratings["gain"] == pytest.approx((5 + 4 + 3 + 2) / 4)
    assert await course_repo.get_review_count(db, course.id) == 4

    rows = await course_repo.list_courses(db, course_ids={course.id})
    _, avg_gain, _, _, _, review_count = rows[0]
    assert avg_gain == pytest.approx(3.5)
    assert review_count == 4


@pytest.mark.asyncio
async def test_only_collapsed_reviews_yield_empty_aggregates(db: AsyncSession) -> None:
    course = await _course_with_reviews(db, {"collapsed": 1})
    assert (await course_repo.get_avg_ratings(db, course.id))["gain"] == 0.0
    assert await course_repo.get_review_count(db, course.id) == 0
    rows = await course_repo.list_courses(db, course_ids={course.id})
    assert rows[0][1] == 0.0
    assert rows[0][5] == 0
