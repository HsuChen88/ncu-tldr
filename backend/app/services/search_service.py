import logging
from typing import Protocol, runtime_checkable

from sqlalchemy import exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.college import College
from app.models.course import Course
from app.models.course_college import CourseCollege
from app.models.course_department import CourseDepartment
from app.models.course_teacher import CourseTeacher
from app.models.department import Department
from app.models.teacher import Teacher

logger = logging.getLogger(__name__)


@runtime_checkable
class SearchProvider(Protocol):
    async def get_matching_course_ids(self, query: str, db: AsyncSession) -> set[int]: ...


class DatabaseSearchProvider:
    async def get_matching_course_ids(self, query: str, db: AsyncSession) -> set[int]:
        pattern = f"%{query}%"

        teacher_exists = exists(
            select(CourseTeacher.course_id)
            .join(Teacher, Teacher.id == CourseTeacher.teacher_id)
            .where(
                CourseTeacher.course_id == Course.id,
                Teacher.name.ilike(pattern),
            )
        )

        dept_exists = exists(
            select(CourseDepartment.course_id)
            .join(Department, Department.id == CourseDepartment.department_id)
            .where(
                CourseDepartment.course_id == Course.id,
                Department.name.ilike(pattern),
            )
        )

        college_exists = exists(
            select(CourseCollege.course_id)
            .join(College, College.id == CourseCollege.college_id)
            .where(
                CourseCollege.course_id == Course.id,
                College.name.ilike(pattern),
            )
        )

        stmt = select(Course.id).where(
            or_(
                Course.title.ilike(pattern),
                Course.class_no.ilike(pattern),
                teacher_exists,
                dept_exists,
                college_exists,
            )
        )

        result = await db.execute(stmt)
        ids = set(result.scalars().all())
        logger.debug("DatabaseSearchProvider query=%s matched=%s", query, len(ids))
        return ids


class SearchService:
    def __init__(self, providers: list[SearchProvider]) -> None:
        self._providers = providers

    async def get_matching_course_ids(self, query: str, db: AsyncSession) -> set[int]:
        result: set[int] = set()
        for provider in self._providers:
            result |= await provider.get_matching_course_ids(query, db)
        return result


search_service = SearchService(providers=[DatabaseSearchProvider()])
