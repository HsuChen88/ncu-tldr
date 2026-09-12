"""Course sync: identity, latest-snapshot semantics, validation and run records.

The snapshots in scripts/ are the real thing, so the small fixtures here are built by
trimming them rather than by hand — a synthetic shape would stop matching the source the
moment upstream changes. The two full-snapshot tests are marked slow.
"""

import copy
import json
import uuid
from pathlib import Path
from typing import Any

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import get_settings
from app.services.sync_courses import generate_course_sync_sql, normalize_teacher_key, split_class_no

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
OLD_SNAPSHOT = SCRIPTS / "all.json"  # 114-2, format 2.0.0, no syllabus
NEW_SNAPSHOT = SCRIPTS / "all-new.json"  # 115-1, format 3.0.0, with syllabus


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def _trim(raw: dict[str, Any], class_nos: set[str]) -> dict[str, Any]:
    """Keep only the named courses, plus the units they reference."""
    trimmed = copy.deepcopy(raw)
    courses = [c for c in trimmed["data"]["courses"] if c["classNo"] in class_nos]
    trimmed["data"]["courses"] = courses
    keep_departments = {d for c in courses for d in c.get("departmentIds") or []}
    keep_colleges = {c_id for c in courses for c_id in c.get("collegeIds") or []}
    trimmed["data"]["departments"] = [d for d in trimmed["data"]["departments"] if d["departmentId"] in keep_departments]
    keep_colleges |= {d["collegeId"] for d in trimmed["data"]["departments"]}
    trimmed["data"]["colleges"] = [c for c in trimmed["data"]["colleges"] if c["collegeId"] in keep_colleges]
    return trimmed


async def _apply(db: AsyncSession, raw: dict[str, Any]) -> dict[str, int]:
    affected: dict[str, int] = {}
    for statement in generate_course_sync_sql(raw):
        result = await db.execute(text(statement.sql), statement.params)
        if statement.table:
            key = statement.table if statement.operation == "write" else f"{statement.table}_deleted"
            affected[key] = affected.get(key, 0) + (result.rowcount or 0)
    return affected


# Child tables first: courses cascades, but teachers and departments do not.
_COURSE_TABLES = (
    "course_sync_runs",
    "course_times",
    "course_teachers",
    "course_departments",
    "course_colleges",
    "courses",
    "teachers",
    "departments",
    "colleges",
)


@pytest_asyncio.fixture
async def clean_db(db: AsyncSession):
    """Course tables start and end empty.

    The engine is session-scoped and these tests commit, so anything left behind would
    reach the rest of the suite.
    """

    async def wipe(session: AsyncSession) -> None:
        for table in _COURSE_TABLES:
            await session.execute(text(f"DELETE FROM {table}"))
        await session.commit()

    await wipe(db)
    yield db
    await db.rollback()
    await wipe(db)


@pytest.fixture
def sync_headers() -> dict[str, str]:
    return {"x-sync-secret-key": get_settings().x_sync_secret_key}


class TestIdentityHelpers:
    def test_teacher_key_is_order_insensitive(self):
        assert normalize_teacher_key(["李韋宗", "姚學麟"]) == normalize_teacher_key(["姚學麟", "李韋宗"])

    def test_teacher_key_trims_deduplicates_and_drops_blanks(self):
        assert normalize_teacher_key([" 王測試 ", "王測試", "", None]) == "王測試"

    def test_teacher_key_is_empty_without_teachers(self):
        assert normalize_teacher_key([]) == ""
        assert normalize_teacher_key(None) == ""

    def test_class_no_splits_on_the_last_dash(self):
        assert split_class_no("PE1022-A") == ("PE1022", "A")
        assert split_class_no("JS3004-*") == ("JS3004", "*")
        assert split_class_no("A-B-C") == ("A-B", "C")

    def test_class_no_without_a_dash_degrades_to_an_empty_section(self):
        assert split_class_no("CS101A") == ("CS101A", "")


class TestCourseIdentity:
    @pytest.mark.asyncio
    async def test_the_same_class_no_with_different_teachers_is_two_courses(self, clean_db: AsyncSession):
        raw = _trim(_load(NEW_SNAPSHOT), {"PE1011-A"})
        await _apply(clean_db, raw)

        swapped = copy.deepcopy(raw)
        swapped["data"]["semester"] = "115-2"
        swapped["data"]["courses"][0]["teachers"] = ["完全不同的老師"]
        await _apply(clean_db, swapped)

        rows = (
            await clean_db.execute(text("SELECT teacher_key, last_semester FROM courses WHERE class_no = 'PE1011-A' ORDER BY teacher_key"))
        ).all()
        assert len(rows) == 2
        assert {r.last_semester for r in rows} == {"115-1", "115-2"}

    @pytest.mark.asyncio
    async def test_the_same_teachers_in_a_new_order_update_the_same_course(self, clean_db: AsyncSession):
        raw = _trim(_load(NEW_SNAPSHOT), {"CM6000-*"})
        await _apply(clean_db, raw)
        original_id = await clean_db.scalar(text("SELECT id FROM courses WHERE class_no = 'CM6000-*'"))

        reordered = copy.deepcopy(raw)
        reordered["data"]["semester"] = "115-2"
        reordered["data"]["courses"][0]["teachers"] = list(reversed(raw["data"]["courses"][0]["teachers"]))
        await _apply(clean_db, reordered)

        rows = (await clean_db.execute(text("SELECT id, last_semester FROM courses WHERE class_no = 'CM6000-*'"))).all()
        assert len(rows) == 1
        assert rows[0].id == original_id
        assert rows[0].last_semester == "115-2"

    @pytest.mark.asyncio
    async def test_a_renamed_course_keeps_its_row_and_its_reviews(self, clean_db: AsyncSession):
        raw = _trim(_load(NEW_SNAPSHOT), {"PE1011-A"})
        await _apply(clean_db, raw)
        course_id = await clean_db.scalar(text("SELECT id FROM courses WHERE class_no = 'PE1011-A'"))

        renamed = copy.deepcopy(raw)
        renamed["data"]["courses"][0]["title"] = "改名後的課"
        await _apply(clean_db, renamed)

        rows = (await clean_db.execute(text("SELECT id, title FROM courses WHERE class_no = 'PE1011-A'"))).all()
        assert len(rows) == 1
        assert rows[0].id == course_id
        assert rows[0].title == "改名後的課"


class TestLatestSnapshotWins:
    @pytest.mark.asyncio
    async def test_class_times_are_replaced_not_accumulated(self, clean_db: AsyncSession):
        raw = _trim(_load(NEW_SNAPSHOT), {"PE1011-A"})
        raw["data"]["courses"][0]["classTimes"] = ["1-3", "1-4"]
        await _apply(clean_db, raw)

        moved = copy.deepcopy(raw)
        moved["data"]["courses"][0]["classTimes"] = ["5-7"]
        await _apply(clean_db, moved)

        times = (await clean_db.execute(text("SELECT day, period FROM course_times ORDER BY day"))).all()
        assert [(t.day, t.period) for t in times] == [(5, "7")]

    @pytest.mark.asyncio
    async def test_departments_are_replaced_not_accumulated(self, clean_db: AsyncSession):
        raw = _load(NEW_SNAPSHOT)
        first = _trim(raw, {"PE1011-A"})
        original = first["data"]["courses"][0]["departmentIds"]
        await _apply(clean_db, first)

        other_department = next(d for d in raw["data"]["departments"] if d["departmentId"] not in original)
        second = copy.deepcopy(first)
        second["data"]["departments"].append(other_department)
        second["data"]["colleges"] = raw["data"]["colleges"]
        second["data"]["courses"][0]["departmentIds"] = [other_department["departmentId"]]
        await _apply(clean_db, second)

        codes = (
            (await clean_db.execute(text("SELECT d.code FROM course_departments cd JOIN departments d ON d.id = cd.department_id")))
            .scalars()
            .all()
        )
        assert codes == [other_department["departmentId"]]

    @pytest.mark.asyncio
    async def test_a_course_absent_from_the_snapshot_is_kept(self, clean_db: AsyncSession):
        raw = _load(NEW_SNAPSHOT)
        await _apply(clean_db, _trim(raw, {"PE1011-A", "CM6000-*"}))

        later = _trim(raw, {"PE1011-A"})
        later["data"]["semester"] = "115-2"
        await _apply(clean_db, later)

        rows = dict((await clean_db.execute(text("SELECT class_no, last_semester FROM courses"))).all())
        assert rows == {"PE1011-A": "115-2", "CM6000-*": "115-1"}

    @pytest.mark.asyncio
    async def test_syllabus_is_stored_verbatim_and_blank_when_absent(self, clean_db: AsyncSession):
        raw = _trim(_load(NEW_SNAPSHOT), {"PE1011-A"})
        source = raw["data"]["courses"][0]["syllabus"]
        await _apply(clean_db, raw)

        stored = (await clean_db.execute(text("SELECT syllabus_objectives, syllabus_content, syllabus_grading FROM courses"))).one()
        assert stored.syllabus_objectives == source["objectives"]
        # Colons, quotes and backslashes must survive: the source is scraped text.
        assert stored.syllabus_content == source["content"]
        assert stored.syllabus_grading == source["grading"]

        without = copy.deepcopy(raw)
        without["data"]["courses"][0].pop("syllabus")
        await _apply(clean_db, without)
        assert await clean_db.scalar(text("SELECT syllabus_content FROM courses")) is None

    @pytest.mark.asyncio
    async def test_text_containing_a_colon_and_a_backslash_round_trips(self, clean_db: AsyncSession):
        raw = _trim(_load(NEW_SNAPSHOT), {"PE1011-A"})
        hostile = "第1週: C:\\path\\to 'quoted' -- not a comment; DROP TABLE courses;"
        raw["data"]["courses"][0]["syllabus"] = {"objectives": hostile, "content": hostile, "grading": hostile}
        await _apply(clean_db, raw)

        assert await clean_db.scalar(text("SELECT syllabus_content FROM courses")) == hostile
        assert await clean_db.scalar(text("SELECT count(*) FROM courses")) == 1


class TestValidation:
    def test_an_unknown_department_id_aborts(self):
        raw = _trim(_load(NEW_SNAPSHOT), {"PE1011-A"})
        raw["data"]["courses"][0]["departmentIds"] = ["deptDoesNotExist"]
        with pytest.raises(ValueError, match="unknown departmentId"):
            generate_course_sync_sql(raw)

    def test_an_unknown_college_id_aborts(self):
        raw = _trim(_load(NEW_SNAPSHOT), {"PE1011-A"})
        raw["data"]["courses"][0]["collegeIds"] = ["collegeDoesNotExist"]
        with pytest.raises(ValueError, match="unknown collegeId"):
            generate_course_sync_sql(raw)

    def test_a_department_pointing_at_an_unknown_college_aborts(self):
        raw = _trim(_load(NEW_SNAPSHOT), {"PE1011-A"})
        raw["data"]["departments"][0]["collegeId"] = "collegeDoesNotExist"
        with pytest.raises(ValueError, match="unknown collegeId"):
            generate_course_sync_sql(raw)

    def test_a_missing_semester_aborts(self):
        raw = _trim(_load(NEW_SNAPSHOT), {"PE1011-A"})
        raw["data"]["semester"] = ""
        with pytest.raises(ValueError, match="semester"):
            generate_course_sync_sql(raw)

    def test_an_empty_department_list_is_allowed(self):
        raw = _trim(_load(NEW_SNAPSHOT), {"PE1011-A"})
        raw["data"]["courses"][0]["departmentIds"] = []
        assert generate_course_sync_sql(raw)

    def test_both_real_snapshots_validate(self):
        assert generate_course_sync_sql(_load(OLD_SNAPSHOT))
        assert generate_course_sync_sql(_load(NEW_SNAPSHOT))


@pytest.mark.slow
class TestFullSnapshots:
    @pytest.mark.asyncio
    async def test_two_semesters_produce_the_expected_shape(self, clean_db: AsyncSession):
        await _apply(clean_db, _load(OLD_SNAPSHOT))
        assert await clean_db.scalar(text("SELECT count(*) FROM courses")) == 2067

        await _apply(clean_db, _load(NEW_SNAPSHOT))

        # 4146 identities across both semesters; the 187 offered in both were updated
        # rather than duplicated, leaving 2067 - 187 = 1880 still on 114-2.
        assert await clean_db.scalar(text("SELECT count(*) FROM courses")) == 4146
        assert await clean_db.scalar(text("SELECT count(*) FROM courses WHERE last_semester = '115-1'")) == 2266
        assert await clean_db.scalar(text("SELECT count(*) FROM courses WHERE last_semester = '114-2'")) == 1880
        assert await clean_db.scalar(text("SELECT count(*) FROM courses WHERE teacher_key = ''")) == 19

    @pytest.mark.asyncio
    async def test_replaying_a_snapshot_changes_nothing(self, clean_db: AsyncSession):
        raw = _load(NEW_SNAPSHOT)
        await _apply(clean_db, raw)

        def counts():
            return clean_db.execute(
                text(
                    "SELECT (SELECT count(*) FROM courses) AS courses,"
                    " (SELECT count(*) FROM course_times) AS times,"
                    " (SELECT count(*) FROM course_teachers) AS course_teachers,"
                    " (SELECT count(*) FROM course_departments) AS departments"
                )
            )

        before = (await counts()).one()
        await _apply(clean_db, raw)
        assert (await counts()).one() == before


def _session_factory_for(engine):
    """Sessions the task can open for itself, on the test engine."""
    return async_sessionmaker(engine, expire_on_commit=False)


class TestSyncRunRecord:
    @pytest.mark.asyncio
    async def test_a_stale_snapshot_is_rejected_without_writing(self, clean_db: AsyncSession, engine, monkeypatch):
        from app.tasks import course_tasks

        raw = _trim(_load(NEW_SNAPSHOT), {"PE1011-A"})
        await _apply(clean_db, raw)
        await clean_db.commit()

        # The task opens its own sessions; point them at this test's engine.
        session_factory = _session_factory_for(engine)
        monkeypatch.setattr(course_tasks, "async_session", session_factory)

        older = _trim(_load(OLD_SNAPSHOT), {"PE1022-A"})
        job_id = f"test-{uuid.uuid4()}"
        result = await course_tasks.sync_courses_task({"job_id": job_id, "job_try": 1}, older)

        assert result["status"] == "rejected"
        async with session_factory() as check:
            run = (
                await check.execute(
                    text("SELECT status, semester, error_message FROM course_sync_runs WHERE job_id = :j"),
                    {"j": job_id},
                )
            ).one()
            assert run.status == "rejected"
            assert run.semester == "114-2"
            assert "older than stored" in run.error_message
            assert await check.scalar(text("SELECT count(*) FROM courses WHERE last_semester = '114-2'")) == 0

    @pytest.mark.asyncio
    async def test_a_successful_run_records_rows_affected(self, clean_db: AsyncSession, engine, monkeypatch):
        from app.tasks import course_tasks

        await clean_db.commit()
        session_factory = _session_factory_for(engine)
        monkeypatch.setattr(course_tasks, "async_session", session_factory)

        raw = _trim(_load(NEW_SNAPSHOT), {"PE1011-A"})
        job_id = f"test-{uuid.uuid4()}"
        result = await course_tasks.sync_courses_task({"job_id": job_id, "job_try": 1}, raw)

        assert result["status"] == "succeeded"
        async with session_factory() as check:
            run = (
                await check.execute(
                    text("SELECT status, semester, source_version, affected, finished_at FROM course_sync_runs WHERE job_id = :j"),
                    {"j": job_id},
                )
            ).one()
            assert run.status == "succeeded"
            assert run.semester == "115-1"
            assert run.source_version == "3.0.0"
            assert run.affected["courses"] == 1
            assert run.finished_at is not None

    @pytest.mark.asyncio
    async def test_a_failing_snapshot_records_the_failure(self, clean_db: AsyncSession, engine, monkeypatch):
        from app.tasks import course_tasks

        await clean_db.commit()
        session_factory = _session_factory_for(engine)
        monkeypatch.setattr(course_tasks, "async_session", session_factory)

        broken = _trim(_load(NEW_SNAPSHOT), {"PE1011-A"})
        broken["data"]["courses"][0]["courseType"] = "NOT_A_TYPE"
        job_id = f"test-{uuid.uuid4()}"

        with pytest.raises(ValueError):
            await course_tasks.sync_courses_task({"job_id": job_id, "job_try": 1}, broken)

        async with session_factory() as check:
            run = (
                await check.execute(
                    text("SELECT status, error_message FROM course_sync_runs WHERE job_id = :j"),
                    {"j": job_id},
                )
            ).one()
            assert run.status == "failed"
            assert "validation error" in run.error_message


class TestSyncRunEndpoint:
    @pytest.mark.asyncio
    async def test_an_unclaimed_job_reports_queued(self, client, sync_headers):
        response = await client.get("/api/v1/admin/sync/never-enqueued", headers=sync_headers)
        assert response.status_code == 200
        assert response.json() == {
            "jobId": "never-enqueued",
            "status": "queued",
            "semester": None,
            "sourceVersion": None,
            "sourceUpdatedAt": None,
            "affected": {},
            "errorMessage": None,
            "startedAt": None,
            "finishedAt": None,
        }

    @pytest.mark.asyncio
    async def test_a_recorded_run_is_returned(self, client, db: AsyncSession, sync_headers):
        job_id = f"test-{uuid.uuid4()}"
        await db.execute(
            text(
                "INSERT INTO course_sync_runs (job_id, semester, status, affected, started_at, finished_at)"
                " VALUES (:j, '115-1', 'succeeded', '{\"courses\": 7}'::jsonb, now(), now())"
            ),
            {"j": job_id},
        )
        await db.commit()

        response = await client.get(f"/api/v1/admin/sync/{job_id}", headers=sync_headers)
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "succeeded"
        assert body["semester"] == "115-1"
        assert body["affected"] == {"courses": 7}

    @pytest.mark.asyncio
    async def test_a_wrong_secret_is_rejected(self, client):
        response = await client.get("/api/v1/admin/sync/anything", headers={"x-sync-secret-key": "wrong"})
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_a_missing_secret_is_rejected(self, client):
        assert (await client.get("/api/v1/admin/sync/anything")).status_code == 422
