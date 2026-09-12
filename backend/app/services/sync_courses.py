import logging
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

_VALID_COURSE_TYPES = frozenset({"REQUIRED", "ELECTIVE"})
_TEACHER_KEY_SEPARATOR = "|"

# Relation rows are rebuilt rather than merged, so the DELETE statements need the scope of
# the sync — the courses this snapshot carries. A temp table holds it once instead of every
# relation statement shipping the same 2000-row list again.
_SCOPE_TABLE = "_sync_course_scope"

# How many validation failures the raised message carries; the rest are logged.
_MAX_REPORTED_ERRORS = 5

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SyncStatement:
    """One statement of a sync, tagged with the table it writes.

    Values travel in ``params`` as arrays, never interpolated into ``sql``. Course data is
    scraped text — syllabus content runs to 28k characters and contains quotes, backslashes
    and colons — so hand-escaped literals are both unsafe and wrong: a colon would be read
    as a bind parameter, and escaping backslashes doubles them under the default
    ``standard_conforming_strings``.

    ``table`` is empty for scaffolding, whose row count is not part of the run record.
    ``operation`` keeps the rebuild of a relation table legible in that record: without it
    a delete of 5k stale rows and an insert of 6k fresh ones collapse into one number.
    """

    table: str
    sql: str
    params: dict[str, Any] = field(default_factory=dict)
    operation: str = "write"


def normalize_teacher_key(teachers: Iterable[Any]) -> str:
    """Build the teacher half of a course identity.

    Trim, drop blanks, deduplicate, sort, join with "|". Sorting is what makes a mere
    reordering upstream a no-op rather than a new course; the original order survives in
    ``course_teachers.sort_order``. Must stay in step with the backfill in migration v29 —
    see ADR 0002 §3.2.
    """
    names = {str(t).strip() for t in teachers or [] if t is not None and str(t).strip()}
    return _TEACHER_KEY_SEPARATOR.join(sorted(names))


def split_class_no(class_no: str) -> tuple[str, str]:
    """Split "PE1022-A" into its course number and section.

    Splits on the last "-": all 4333 rows across both snapshots carry the separator, but a
    class number without one degrades to an empty section rather than failing the sync.
    """
    class_no = (class_no or "").strip()
    if "-" not in class_no:
        return class_no, ""
    subject_code, section = class_no.rsplit("-", 1)
    return subject_code, section


def _parse_day_period(token: str) -> tuple[int | None, str | None]:
    token = (token or "").strip()
    if not token:
        return None, None
    if "-" not in token:
        return None, token
    day_s, period = token.split("-", 1)
    day_s = day_s.strip()
    period = period.strip()
    try:
        day = int(day_s)
    except ValueError:
        day = None
    return day, period or None


def _syllabus_fields(course: dict[str, Any]) -> tuple[str | None, str | None, str | None]:
    """Pull the three syllabus texts out of a course.

    Absent in snapshot format 2.0.0 and null for 79 of the 2266 courses in 115-1, so every
    field is optional. Stored verbatim: the source sometimes wraps content and grading in
    literal quotes, and normalising here would stop the stored text matching the source.
    """
    syllabus = course.get("syllabus")
    if not isinstance(syllabus, dict):
        return None, None, None
    return (
        syllabus.get("objectives"),
        syllabus.get("content"),
        syllabus.get("grading"),
    )


def _columns(rows: list[list[Any]], count: int) -> list[list[Any]]:
    """Transpose rows into one list per column, for array parameters."""
    return [[row[index] for row in rows] for index in range(count)]


def parse_snapshot_timestamp(value: Any) -> datetime | None:
    """Parse meta.updatedAt into a datetime.

    A bound timestamptz has to reach the driver as a datetime, not a string. An unparseable
    value falls back to now() at write time rather than failing the whole sync — the field
    is informational and never drives a decision.
    """
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        logger.warning("Unparseable meta.updatedAt=%r; falling back to now()", value)
        return None


def _validate(data: dict[str, Any]) -> None:
    """Reject a snapshot that would otherwise write partial data.

    Course-level required fields were already checked here. The referential checks are the
    addition: department and college links resolve through a JOIN at write time, so an id
    the snapshot never defines silently drops that relation while the course still writes.
    """
    colleges: list[dict[str, Any]] = data.get("colleges", [])
    departments: list[dict[str, Any]] = data.get("departments", [])
    courses: list[dict[str, Any]] = data.get("courses", [])

    errors: list[str] = []

    if not str(data.get("semester") or "").strip():
        errors.append("snapshot is missing data.semester")

    college_ids = {c["collegeId"] for c in colleges if c.get("collegeId")}
    department_ids = {d["departmentId"] for d in departments if d.get("departmentId")}

    for department in departments:
        college_id = department.get("collegeId")
        if college_id and college_id not in college_ids:
            errors.append(f"department {department.get('departmentId')!r} references unknown collegeId={college_id!r}")

    for course in courses:
        serial_no = course.get("serialNo")
        class_no = course.get("classNo")
        title = course.get("title")
        credit = course.get("credit")
        course_type = course.get("courseType")

        if serial_no is None:
            errors.append(f"course missing serialNo: classNo={class_no!r}")
        if not class_no:
            errors.append(f"course missing classNo: serialNo={serial_no!r}")
        if not title:
            errors.append(f"course missing title: serialNo={serial_no!r}")
        if credit is None:
            errors.append(f"course missing credit: serialNo={serial_no!r}")
        if course_type not in _VALID_COURSE_TYPES:
            errors.append(f"course has invalid courseType={course_type!r}: serialNo={serial_no!r}")

        course_department_ids = course.get("departmentIds") or []
        course_college_ids = course.get("collegeIds") or []

        for department_id in course_department_ids:
            if department_id not in department_ids:
                errors.append(f"course {class_no!r} references unknown departmentId={department_id!r}")
        for college_id in course_college_ids:
            if college_id not in college_ids:
                errors.append(f"course {class_no!r} references unknown collegeId={college_id!r}")

        # Legal — a course need not be tagged to any unit — but worth surfacing, since a
        # sudden run of these means the upstream shape changed.
        if not course_department_ids:
            logger.warning("Course %r has no departmentIds", class_no)
        if not course_college_ids:
            logger.warning("Course %r has no collegeIds", class_no)

    if errors:
        for error in errors:
            logger.error("Sync course validation error: %s", error)
        # The first few reasons travel in the message so they reach course_sync_runs:
        # a bare count tells whoever reads the run record nothing about what broke.
        shown = "; ".join(errors[:_MAX_REPORTED_ERRORS])
        if len(errors) > _MAX_REPORTED_ERRORS:
            shown += f"; and {len(errors) - _MAX_REPORTED_ERRORS} more"
        raise ValueError(f"{len(errors)} validation error(s) found. Aborting. {shown}")


def generate_course_sync_sql(raw: dict) -> list[SyncStatement]:
    """Turn one snapshot into the statements that make it the current course data.

    Every statement is an upsert keyed on a stable identity, so replaying a snapshot is a
    no-op. Courses missing from the snapshot are left untouched — a course that stops being
    offered keeps its row and its reviews.
    """
    data = raw.get("data", raw)
    colleges: list[dict[str, Any]] = data.get("colleges", [])
    departments: list[dict[str, Any]] = data.get("departments", [])
    courses: list[dict[str, Any]] = data.get("courses", [])
    semester: str = str(data.get("semester") or "").strip()

    _validate(data)

    logger.info(
        "Generate course sync SQL semester=%s colleges=%s departments=%s courses=%s",
        semester,
        len(colleges),
        len(departments),
        len(courses),
    )

    statements: list[SyncStatement] = []

    # The identity of every course in this snapshot, computed once so no two statements can
    # disagree about it.
    identities = [(str(c["classNo"]).strip(), normalize_teacher_key(c.get("teachers"))) for c in courses]
    scope_class_nos = [class_no for class_no, _ in identities]
    scope_teacher_keys = [teacher_key for _, teacher_key in identities]

    # M0: scope
    statements.append(
        SyncStatement(
            "",
            # Dropped first so a second sync on the same connection, before the previous
            # transaction committed, starts from a clean scope instead of failing.
            f"DROP TABLE IF EXISTS {_SCOPE_TABLE}",
        )
    )
    statements.append(
        SyncStatement(
            "",
            f"CREATE TEMP TABLE {_SCOPE_TABLE} (\n"
            "  class_no TEXT NOT NULL,\n  teacher_key TEXT NOT NULL,\n"
            "  PRIMARY KEY (class_no, teacher_key)\n"
            ") ON COMMIT DROP",
        )
    )
    if identities:
        statements.append(
            SyncStatement(
                "",
                f"INSERT INTO {_SCOPE_TABLE} (class_no, teacher_key)\n"
                "SELECT * FROM unnest(CAST(:class_nos AS text[]), CAST(:teacher_keys AS text[]))",
                {"class_nos": scope_class_nos, "teacher_keys": scope_teacher_keys},
            )
        )

    # M1: colleges
    college_rows = [[c["collegeId"], c["collegeName"]] for c in colleges if c.get("collegeId")]
    if college_rows:
        codes, names = _columns(college_rows, 2)
        statements.append(
            SyncStatement(
                "colleges",
                "INSERT INTO colleges (code, name)\n"
                "SELECT * FROM unnest(CAST(:codes AS text[]), CAST(:names AS text[]))\n"
                "ON CONFLICT (code) DO UPDATE SET\n  name = EXCLUDED.name",
                {"codes": codes, "names": names},
            )
        )

    # M2: departments
    dept_rows = [
        [d["departmentId"], d["departmentName"], d["collegeId"]] for d in departments if d.get("departmentId") and d.get("collegeId")
    ]
    if dept_rows:
        codes, names, college_codes = _columns(dept_rows, 3)
        statements.append(
            SyncStatement(
                "departments",
                "INSERT INTO departments (code, name, college_id)\n"
                "SELECT v.code, v.name, c.id\n"
                "FROM unnest(CAST(:codes AS text[]), CAST(:names AS text[]), CAST(:college_codes AS text[]))\n"
                "  AS v(code, name, college_code)\n"
                "JOIN colleges c ON c.code = v.college_code\n"
                "ON CONFLICT (code) DO UPDATE SET\n"
                "  name = EXCLUDED.name,\n  college_id = EXCLUDED.college_id",
                {"codes": codes, "names": names, "college_codes": college_codes},
            )
        )

    # M3: teachers
    teachers = sorted({name for _, teacher_key in identities for name in teacher_key.split(_TEACHER_KEY_SEPARATOR) if name})
    if teachers:
        statements.append(
            SyncStatement(
                "teachers",
                "INSERT INTO teachers (name)\nSELECT * FROM unnest(CAST(:names AS text[]))\nON CONFLICT (name) DO NOTHING",
                {"names": teachers},
            )
        )

    # M4: courses
    course_rows = []
    for course, (class_no, teacher_key) in zip(courses, identities, strict=True):
        subject_code, section = split_class_no(class_no)
        objectives, content, grading = _syllabus_fields(course)
        course_rows.append(
            [
                class_no,
                subject_code,
                section,
                teacher_key,
                course.get("title"),
                course.get("credit"),
                course.get("passwordCard") or "NONE",
                course.get("courseType"),
                objectives,
                content,
                grading,
                course.get("serialNo"),
            ]
        )

    if course_rows:
        (
            class_nos,
            subject_codes,
            sections,
            teacher_keys,
            titles,
            credits,
            password_cards,
            course_types,
            objectives,
            contents,
            gradings,
            external_ids,
        ) = _columns(course_rows, 12)
        statements.append(
            SyncStatement(
                "courses",
                "INSERT INTO courses (\n"
                "  class_no, subject_code, section, teacher_key, title, credit, password_card,\n"
                "  course_type, syllabus_objectives, syllabus_content, syllabus_grading,\n"
                "  latest_external_id, last_semester\n"
                ")\n"
                "SELECT v.class_no, v.subject_code, v.section, v.teacher_key, v.title, v.credit,\n"
                "       v.password_card, v.course_type::course_type_enum, v.objectives, v.content,\n"
                "       v.grading, v.external_id, :semester\n"
                "FROM unnest(\n"
                "  CAST(:class_nos AS text[]), CAST(:subject_codes AS text[]), CAST(:sections AS text[]), CAST(:teacher_keys AS text[]),\n"
                "  CAST(:titles AS text[]), CAST(:credits AS smallint[]), CAST(:password_cards AS text[]), CAST(:course_types AS text[]),\n"
                "  CAST(:objectives AS text[]), CAST(:contents AS text[]), CAST(:gradings AS text[]), CAST(:external_ids AS integer[])\n"
                ") AS v(class_no, subject_code, section, teacher_key, title, credit, password_card,\n"
                "       course_type, objectives, content, grading, external_id)\n"
                "ON CONFLICT (class_no, teacher_key) DO UPDATE SET\n"
                "  subject_code = EXCLUDED.subject_code,\n  section = EXCLUDED.section,\n"
                "  title = EXCLUDED.title,\n  credit = EXCLUDED.credit,\n"
                "  password_card = EXCLUDED.password_card,\n  course_type = EXCLUDED.course_type,\n"
                "  syllabus_objectives = EXCLUDED.syllabus_objectives,\n"
                "  syllabus_content = EXCLUDED.syllabus_content,\n"
                "  syllabus_grading = EXCLUDED.syllabus_grading,\n"
                "  latest_external_id = EXCLUDED.latest_external_id,\n"
                "  last_semester = EXCLUDED.last_semester,\n  updated_at = now()",
                {
                    "class_nos": class_nos,
                    "subject_codes": subject_codes,
                    "sections": sections,
                    "teacher_keys": teacher_keys,
                    "titles": titles,
                    "credits": credits,
                    "password_cards": password_cards,
                    "course_types": course_types,
                    "objectives": objectives,
                    "contents": contents,
                    "gradings": gradings,
                    "external_ids": external_ids,
                    "semester": semester,
                },
            )
        )

    # M5: relations
    teacher_rows, time_rows, course_dept_rows, course_college_rows = [], [], [], []
    seen_times: set[tuple[str, str, int, str]] = set()

    for course, (class_no, teacher_key) in zip(courses, identities, strict=True):
        for order, name in enumerate(course.get("teachers") or []):
            name = (name or "").strip()
            if name:
                teacher_rows.append([class_no, teacher_key, name, order])

        for token in course.get("classTimes") or []:
            day, period = _parse_day_period(token)
            if day is not None and period is not None:
                key = (class_no, teacher_key, day, period)
                if key not in seen_times:
                    seen_times.add(key)
                    time_rows.append([class_no, teacher_key, day, period])

        for department_id in course.get("departmentIds") or []:
            department_id = (department_id or "").strip()
            if department_id:
                course_dept_rows.append([class_no, teacher_key, department_id])

        for college_id in course.get("collegeIds") or []:
            college_id = (college_id or "").strip()
            if college_id:
                course_college_rows.append([class_no, teacher_key, college_id])

    if teacher_rows:
        # No delete pass: the teacher set is pinned by teacher_key, so a row's teachers
        # never change. Only sort_order can move.
        class_nos, teacher_keys, names, orders = _columns(teacher_rows, 4)
        statements.append(
            SyncStatement(
                "course_teachers",
                "INSERT INTO course_teachers (course_id, teacher_id, sort_order)\n"
                "SELECT c.id, t.id, v.sort_order\n"
                "FROM unnest(CAST(:class_nos AS text[]), CAST(:teacher_keys AS text[]), CAST(:names AS text[]),\n"
                "             CAST(:orders AS smallint[]))\n"
                "  AS v(class_no, teacher_key, teacher_name, sort_order)\n"
                "JOIN courses c ON c.class_no = v.class_no AND c.teacher_key = v.teacher_key\n"
                "JOIN teachers t ON t.name = v.teacher_name\n"
                "ON CONFLICT (course_id, teacher_id) DO UPDATE SET\n"
                "  sort_order = EXCLUDED.sort_order",
                {"class_nos": class_nos, "teacher_keys": teacher_keys, "names": names, "orders": orders},
            )
        )

    # course_times, course_departments and course_colleges hold the latest snapshot, so they
    # are rebuilt for the courses in scope. Merging would keep stale rows forever — 166 of
    # the 325 courses shared by the two snapshots change class times.
    statements.append(_delete_in_scope("course_times"))
    if time_rows:
        class_nos, teacher_keys, days, periods = _columns(time_rows, 4)
        statements.append(
            SyncStatement(
                "course_times",
                "INSERT INTO course_times (course_id, day, period)\n"
                "SELECT c.id, v.day, v.period\n"
                "FROM unnest(CAST(:class_nos AS text[]), CAST(:teacher_keys AS text[]), CAST(:days AS smallint[]),\n"
                "             CAST(:periods AS text[]))\n"
                "  AS v(class_no, teacher_key, day, period)\n"
                "JOIN courses c ON c.class_no = v.class_no AND c.teacher_key = v.teacher_key\n"
                "ON CONFLICT (course_id, day, period) DO NOTHING",
                {"class_nos": class_nos, "teacher_keys": teacher_keys, "days": days, "periods": periods},
            )
        )

    for table, rows, column, join_table, join_alias in (
        ("course_departments", course_dept_rows, "department_id", "departments", "d"),
        ("course_colleges", course_college_rows, "college_id", "colleges", "col"),
    ):
        statements.append(_delete_in_scope(table))
        if not rows:
            continue
        class_nos, teacher_keys, codes = _columns(rows, 3)
        statements.append(
            SyncStatement(
                table,
                f"INSERT INTO {table} (course_id, {column})\n"
                f"SELECT c.id, {join_alias}.id\n"
                "FROM unnest(CAST(:class_nos AS text[]), CAST(:teacher_keys AS text[]), CAST(:codes AS text[]))\n"
                "  AS v(class_no, teacher_key, code)\n"
                "JOIN courses c ON c.class_no = v.class_no AND c.teacher_key = v.teacher_key\n"
                f"JOIN {join_table} {join_alias} ON {join_alias}.code = v.code\n"
                f"ON CONFLICT (course_id, {column}) DO NOTHING",
                {"class_nos": class_nos, "teacher_keys": teacher_keys, "codes": codes},
            )
        )

    # M6: metadata
    meta = raw.get("meta", {})
    updated_at = parse_snapshot_timestamp(meta.get("updatedAt"))
    statements.append(
        SyncStatement(
            "metadata",
            "INSERT INTO metadata (id, version, last_update_time)\n"
            f"VALUES (1, :version, {'CAST(:updated_at AS timestamptz)' if updated_at else 'now()'})\n"
            "ON CONFLICT (id) DO UPDATE SET\n"
            "  version = EXCLUDED.version,\n  last_update_time = EXCLUDED.last_update_time",
            {"version": meta.get("version", "unknown"), **({"updated_at": updated_at} if updated_at else {})},
        )
    )

    logger.info("Generated %s SQL statements for course sync", len(statements))
    return statements


def _delete_in_scope(table: str) -> SyncStatement:
    return SyncStatement(
        table,
        f"DELETE FROM {table}\nWHERE course_id IN (\n"
        "  SELECT c.id FROM courses c\n"
        f"  JOIN {_SCOPE_TABLE} s ON s.class_no = c.class_no AND s.teacher_key = c.teacher_key\n"
        ")",
        operation="delete",
    )
