import uuid

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.course import Course
from app.models.review import Review
from app.models.user import User
from app.repositories.review_repo import review_repo


@pytest_asyncio.fixture
async def course(db: AsyncSession) -> Course:
    course = Course(
        class_no=f"ELIG-{uuid.uuid4()}",
        subject_code="ELIG",
        section="A",
        teacher_key="",
        title="Eligible course",
        credit=3,
        course_type="ELECTIVE",
    )
    db.add(course)
    await db.flush()
    return course


@pytest.mark.asyncio
async def test_list_summary_eligible_only_accepted_current_version(db: AsyncSession, course: Course) -> None:

    user = User(email=f"{uuid.uuid4().hex[:8]}@cc.ncu.edu.tw", hashed_password="x", display_name="u", email_verified=True)
    db.add(user)
    await db.flush()

    def mk(status: str, version: int = 1, moderated: int | None = 1, deleted: bool = False) -> Review:
        return Review(
            course_id=course.id,
            user_id=user.id,
            semester="114-1",
            content="c",
            version=version,
            moderation_status=status,
            moderated_version=moderated,
            is_deleted=deleted,
        )

    good = mk("accepted")
    rows = [
        good,
        mk("accepted", version=2, moderated=1),
        mk("accepted", moderated=None),
        mk("pending"),
        mk("needs_review"),
        mk("collapsed"),
    ]
    rows += [mk("not_required"), mk("accepted", deleted=True)]
    db.add_all(rows)
    await db.flush()
    eligible = await review_repo.list_summary_eligible(db, course.id)
    assert [r.id for r in eligible] == [good.id]
