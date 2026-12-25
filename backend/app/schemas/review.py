from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RatingsIn(BaseModel):
    gain: int | None = None
    high_score: int | None = Field(alias="highScore", default=None)
    easiness: int | None = None
    teacher_style: int | None = Field(alias="teacherStyle", default=None)
    model_config = ConfigDict(populate_by_name=True)


class ReviewCreate(BaseModel):
    semester: str
    content: str | None = None
    ratings: RatingsIn | None = None
    weekly_hours: int | None = Field(alias="weeklyHours", default=None)
    textbook: str | None = None
    model_config = ConfigDict(populate_by_name=True)

    @model_validator(mode="after")
    def require_review_detail(self) -> "ReviewCreate":
        ratings = self.ratings
        has_rating = ratings is not None and any(
            value is not None and value > 0 for value in (ratings.gain, ratings.high_score, ratings.easiness, ratings.teacher_style)
        )
        if not (has_rating or self.weekly_hours is not None or (self.textbook or "").strip() or (self.content or "").strip()):
            raise ValueError("請至少填寫一項評價內容")
        return self


class RatingsPatch(BaseModel):
    """Partial ratings: an omitted key is unchanged; ``null`` (or 0) clears that rating."""

    gain: int | None = None
    high_score: int | None = Field(alias="highScore", default=None)
    easiness: int | None = None
    teacher_style: int | None = Field(alias="teacherStyle", default=None)
    model_config = ConfigDict(populate_by_name=True)


class ReviewUpdate(BaseModel):
    """PATCH body. Every field is optional.

    Clearing convention: a key that is omitted is left unchanged; a key sent as an explicit
    ``null`` clears the field (``content``, ``weeklyHours``, ``textbook``, individual ratings).
    ``semester`` is required on a review, so ``null`` for it is rejected. The service detects
    "sent" through ``model_fields_set``.
    """

    semester: str | None = None
    content: str | None = None
    ratings: RatingsPatch | None = None
    weekly_hours: int | None = Field(alias="weeklyHours", default=None)
    textbook: str | None = None
    model_config = ConfigDict(populate_by_name=True)

    @model_validator(mode="after")
    def semester_not_null(self) -> "ReviewUpdate":
        if "semester" in self.model_fields_set and not (self.semester or "").strip():
            raise ValueError("semester cannot be cleared")
        return self


class RatingsOut(BaseModel):
    gain: float | None = None
    high_score: float | None = Field(alias="highScore", default=None)
    easiness: float | None = None
    teacher_style: float | None = Field(alias="teacherStyle", default=None)
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class CourseCommentOut(BaseModel):
    id: int
    user: str
    title: str
    content: str | None
    date: str
    likes: int
    dislikes: int
    parent_id: int | None = Field(alias="parentId", default=None)
    is_deleted: bool = Field(alias="isDeleted", default=False)
    can_delete: bool = Field(alias="canDelete", default=False)
    user_reaction: Literal["like", "dislike"] | None = Field(alias="userReaction", default=None)
    ratings: RatingsOut | None = None
    semester: str | None = None
    weekly_hours: int | None = Field(alias="weeklyHours", default=None)
    textbook: str | None = None
    is_collapsed: bool = Field(alias="isCollapsed", default=False)
    is_under_review: bool = Field(alias="isUnderReview", default=False)
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class MyReviewOut(CourseCommentOut):
    moderation_status: str = Field(alias="moderationStatus", default="not_required")
    course_name: str = Field(alias="courseName")
    course_id: int = Field(alias="courseId")
