from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ENUM
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

course_type_enum = ENUM("REQUIRED", "ELECTIVE", name="course_type_enum", create_type=False)


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    class_no: Mapped[str] = mapped_column(Text, nullable=False)
    # Course number without the section suffix ("PE1022" of "PE1022-A"). Not part of the
    # identity — it exists so the many teacher variants of one course number can be
    # grouped in search results. See ADR 0002 §3.1.
    subject_code: Mapped[str] = mapped_column(Text, nullable=False)
    section: Mapped[str] = mapped_column(Text, nullable=False)
    # Normalised teacher set: trimmed, deduplicated, sorted, joined with "|". Together
    # with class_no this is the course identity, so a class number taught by a different
    # set of teachers is a different course. Must always match course_teachers — see
    # ADR 0002 §3.2.
    teacher_key: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    credit: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    password_card: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'NONE'"))
    course_type: Mapped[str] = mapped_column(course_type_enum, nullable=False)
    # Syllabus, added by snapshot format 3.0.0. Nullable because older snapshots carry no
    # syllabus at all and 79 of 2266 courses in 115-1 leave it null; a snapshot without the
    # field blanks these, in line with the latest-snapshot-wins rule.
    syllabus_objectives: Mapped[str | None] = mapped_column(Text)
    syllabus_content: Mapped[str | None] = mapped_column(Text)
    syllabus_grading: Mapped[str | None] = mapped_column(Text)
    # serialNo of the most recent snapshot. Traceability back to the source record only:
    # it is reused across semesters for unrelated courses, so it identifies nothing.
    latest_external_id: Mapped[int | None] = mapped_column(Integer)
    last_semester: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))

    course_teachers: Mapped[list["CourseTeacher"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="course", cascade="all, delete-orphan"
    )
    course_times: Mapped[list["CourseTime"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="course", cascade="all, delete-orphan"
    )
    course_departments: Mapped[list["CourseDepartment"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="course", cascade="all, delete-orphan"
    )
    course_colleges: Mapped[list["CourseCollege"]] = relationship(  # type: ignore[name-defined]  # noqa: F821
        back_populates="course", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("class_no", "teacher_key", name="uq_courses_class_no_teacher_key"),
        Index("idx_courses_subject_code", "subject_code"),
        CheckConstraint("credit >= 0", name="ck_courses_credit_nonnegative"),
    )
