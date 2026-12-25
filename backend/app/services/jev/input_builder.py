from __future__ import annotations

from typing import TYPE_CHECKING

from app.services.jev.errors import JevPermanentError
from app.services.jev.types import CourseFacts, JevInput

if TYPE_CHECKING:
    from app.models.course import Course
    from app.models.review import Review


def build_jev_input(review: Review, course: Course, teacher_names: list[str]) -> JevInput:
    """Build the provider input from review text and course basics only.

    Never includes user/account data, reactions, ratings, or other on-site behaviour.
    """
    text = (review.content or "").strip()
    if not text:
        raise JevPermanentError("jev_invalid_input")

    same_semester = course.last_semester is not None and course.last_semester == review.semester
    facts = CourseFacts(
        course_id=course.id,
        title=course.title,
        class_no=course.class_no,
        credit=course.credit,
        course_type=str(getattr(course.course_type, "value", course.course_type)),
        teachers=list(teacher_names),
        last_semester=course.last_semester,
        same_semester=same_semester,
        syllabus_objectives=course.syllabus_objectives if same_semester else None,
        syllabus_content=course.syllabus_content if same_semester else None,
        syllabus_grading=course.syllabus_grading if same_semester else None,
    )
    return JevInput(
        review_id=review.id,
        review_version=getattr(review, "version", 1),
        review_semester=review.semester,
        review_text=text,
        course=facts,
    )
