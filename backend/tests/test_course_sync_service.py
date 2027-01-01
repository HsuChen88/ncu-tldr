"""Course sync runs: archiving, dedup, the stale guard, failures, alerts and the CLI.

The sync statements themselves are covered in test_sync_courses.py; these tests are about
what gets recorded around them. Fixtures are trimmed from the real snapshots.
"""

import asyncio
import copy
import json
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.cli import course_sync as cli
from app.config import get_settings
from app.services import course_sync_alerts
from app.services.course_sync_service import SyncOutcome, import_snapshot, record_failure, snapshot_digest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
OLD_SNAPSHOT = SCRIPTS / "all.json"  # 114-2
NEW_SNAPSHOT = SCRIPTS / "all-new.json"  # 115-1

_TABLES = (
    "course_sync_runs",
    "course_sync_snapshots",
    "course_times",
    "course_teachers",
    "course_departments",
    "course_colleges",
    "courses",
    "teachers",
    "departments",
    "colleges",
)


def _trim(path: Path, class_nos: set[str]) -> dict[str, Any]:
    raw = json.loads(path.read_text())
    courses = [c for c in raw["data"]["courses"] if c["classNo"] in class_nos]
    raw["data"]["courses"] = courses
    departments = {d for c in courses for d in c.get("departmentIds") or []}
    raw["data"]["departments"] = [d for d in raw["data"]["departments"] if d["departmentId"] in departments]
    colleges = {c_id for c in courses for c_id in c.get("collegeIds") or []} | {d["collegeId"] for d in raw["data"]["departments"]}
    raw["data"]["colleges"] = [c for c in raw["data"]["colleges"] if c["collegeId"] in colleges]
    return raw


@pytest.fixture
def snapshot() -> dict[str, Any]:
    return _trim(NEW_SNAPSHOT, {"PE1011-A"})


@pytest_asyncio.fixture
async def sessions(engine):
    """A session factory on the test engine, with course and sync tables wiped around each test."""
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def wipe() -> None:
        async with factory() as db, db.begin():
            for table in _TABLES:
                await db.execute(text(f"DELETE FROM {table}"))

    await wipe()
    yield factory
    await wipe()


async def _run_row(factory, run_id: int):
    async with factory() as db:
        return (await db.execute(text("SELECT * FROM course_sync_runs WHERE id = :id"), {"id": run_id})).mappings().one()


async def _count(factory, sql: str) -> int:
    async with factory() as db:
        return await db.scalar(text(sql))


class TestDigest:
    def test_meta_does_not_change_the_digest(self, snapshot):
        later = copy.deepcopy(snapshot)
        later["meta"]["updatedAt"] = "2099-01-01T00:00:00.000Z"
        assert snapshot_digest(later) == snapshot_digest(snapshot)

    def test_data_changes_the_digest(self, snapshot):
        changed = copy.deepcopy(snapshot)
        changed["data"]["courses"][0]["title"] = "改名"
        assert snapshot_digest(changed) != snapshot_digest(snapshot)


class TestImport:
    @pytest.mark.asyncio
    async def test_a_successful_import_archives_the_snapshot_and_records_rows(self, sessions, snapshot):
        outcome = await import_snapshot(sessions, snapshot, trigger="scheduled")

        assert outcome.status == "succeeded"
        assert outcome.affected["courses"] == 1
        run = await _run_row(sessions, outcome.run_id)
        assert run["stage"] == "import"
        assert run["trigger"] == "scheduled"
        assert run["semester"] == "115-1"
        assert run["source_version"] == "3.0.0"
        assert run["finished_at"] is not None
        assert run["snapshot_id"] is not None
        async with sessions() as db:
            payload = await db.scalar(text("SELECT payload FROM course_sync_snapshots WHERE id = :id"), {"id": run["snapshot_id"]})
        assert payload == snapshot

    @pytest.mark.asyncio
    async def test_the_same_data_fetched_again_is_unchanged_and_not_archived_twice(self, sessions, snapshot):
        first = await import_snapshot(sessions, snapshot, trigger="scheduled")
        refetched = copy.deepcopy(snapshot)
        refetched["meta"]["updatedAt"] = "2026-09-13T14:08:03.785Z"

        second = await import_snapshot(sessions, refetched, trigger="scheduled")

        assert second.status == "unchanged"
        assert second.affected == {}
        assert not second.failed
        assert await _count(sessions, "SELECT count(*) FROM course_sync_snapshots") == 1
        assert (await _run_row(sessions, second.run_id))["snapshot_id"] == (await _run_row(sessions, first.run_id))["snapshot_id"]

    @pytest.mark.asyncio
    async def test_changed_data_is_applied(self, sessions, snapshot):
        await import_snapshot(sessions, snapshot, trigger="scheduled")
        changed = copy.deepcopy(snapshot)
        changed["data"]["courses"][0]["title"] = "改名後的課"

        outcome = await import_snapshot(sessions, changed, trigger="scheduled")

        assert outcome.status == "succeeded"
        assert await _count(sessions, "SELECT count(*) FROM course_sync_snapshots") == 2
        async with sessions() as db:
            assert await db.scalar(text("SELECT title FROM courses")) == "改名後的課"

    @pytest.mark.asyncio
    async def test_returning_to_earlier_data_is_applied_again(self, sessions, snapshot):
        await import_snapshot(sessions, snapshot, trigger="scheduled")
        changed = copy.deepcopy(snapshot)
        changed["data"]["courses"][0]["title"] = "暫時的名稱"
        await import_snapshot(sessions, changed, trigger="scheduled")

        outcome = await import_snapshot(sessions, snapshot, trigger="scheduled")

        assert outcome.status == "succeeded"
        async with sessions() as db:
            assert await db.scalar(text("SELECT title FROM courses")) == snapshot["data"]["courses"][0]["title"]

    @pytest.mark.asyncio
    async def test_a_stale_snapshot_is_rejected_without_writing(self, sessions, snapshot):
        await import_snapshot(sessions, snapshot, trigger="scheduled")

        outcome = await import_snapshot(sessions, _trim(OLD_SNAPSHOT, {"PE1022-A"}), trigger="scheduled")

        assert outcome.status == "rejected"
        assert outcome.failed
        assert "older than stored" in outcome.error_message
        assert await _count(sessions, "SELECT count(*) FROM courses WHERE last_semester = '114-2'") == 0
        # Archived anyway: the file that was refused is what someone will want to inspect.
        assert (await _run_row(sessions, outcome.run_id))["snapshot_id"] is not None

    @pytest.mark.asyncio
    async def test_an_invalid_snapshot_fails_and_is_kept_for_inspection(self, sessions, snapshot):
        snapshot["data"]["courses"][0]["courseType"] = "NOT_A_TYPE"

        outcome = await import_snapshot(sessions, snapshot, trigger="manual")

        assert outcome.status == "failed"
        assert "validation error" in outcome.error_message
        run = await _run_row(sessions, outcome.run_id)
        assert run["status"] == "failed"
        assert run["snapshot_id"] is not None
        assert await _count(sessions, "SELECT count(*) FROM courses") == 0

    @pytest.mark.asyncio
    async def test_a_database_error_fails_the_run_and_rolls_back(self, sessions, snapshot, monkeypatch):
        from app.services import course_sync_service
        from app.services.sync_courses import SyncStatement, generate_course_sync_sql

        def broken(raw):
            return [*generate_course_sync_sql(raw), SyncStatement("courses", "SELECT * FROM no_such_table")]

        monkeypatch.setattr(course_sync_service, "generate_course_sync_sql", broken)

        outcome = await import_snapshot(sessions, snapshot, trigger="scheduled")

        assert outcome.status == "failed"
        assert "no_such_table" in outcome.error_message
        assert (await _run_row(sessions, outcome.run_id))["status"] == "failed"
        assert await _count(sessions, "SELECT count(*) FROM courses") == 0

    @pytest.mark.asyncio
    async def test_a_payload_without_data_fails_without_a_snapshot(self, sessions):
        outcome = await import_snapshot(sessions, {"meta": {}}, trigger="manual")

        assert outcome.status == "failed"
        assert (await _run_row(sessions, outcome.run_id))["snapshot_id"] is None

    @pytest.mark.asyncio
    async def test_a_run_abandoned_by_a_killed_process_is_closed(self, sessions, snapshot):
        async with sessions() as db, db.begin():
            abandoned = await db.scalar(
                text("INSERT INTO course_sync_runs (status, started_at) VALUES ('running', now() - interval '2 hours') RETURNING id")
            )
            recent = await db.scalar(text("INSERT INTO course_sync_runs (status, started_at) VALUES ('running', now()) RETURNING id"))

        await import_snapshot(sessions, snapshot, trigger="scheduled")

        assert (await _run_row(sessions, abandoned))["status"] == "failed"
        assert "abandoned" in (await _run_row(sessions, abandoned))["error_message"]
        # A recent one may be another importer waiting for the lock.
        assert (await _run_row(sessions, recent))["status"] == "running"


class TestRecordFailure:
    @pytest.mark.asyncio
    async def test_a_fetch_failure_is_recorded(self, sessions):
        outcome = await record_failure(sessions, stage="fetch", trigger="scheduled", message="ETIMEDOUT cis.ncu.edu.tw")

        run = await _run_row(sessions, outcome.run_id)
        assert run["stage"] == "fetch"
        assert run["status"] == "failed"
        assert run["snapshot_id"] is None
        assert run["error_message"] == "ETIMEDOUT cis.ncu.edu.tw"

    @pytest.mark.asyncio
    async def test_a_long_message_is_truncated(self, sessions):
        outcome = await record_failure(sessions, stage="fetch", trigger="manual", message="x" * 5000)
        assert len(outcome.error_message) == 2000


def _outcome(**kwargs: Any) -> SyncOutcome:
    return SyncOutcome(**{"run_id": 7, "status": "failed", "stage": "import", "semester": "115-1", "error_message": "boom", **kwargs})


class TestAlerts:
    def _settings(self, emails: str):
        return get_settings().model_copy(update={"course_sync_alert_emails": emails})

    @pytest.mark.asyncio
    async def test_no_recipients_sends_nothing(self, monkeypatch):
        session_cls = AsyncMock()
        monkeypatch.setattr(course_sync_alerts.aioboto3, "Session", session_cls)
        assert await course_sync_alerts.send_failure_alert(_outcome(), self._settings("")) is False
        session_cls.assert_not_called()

    @pytest.mark.asyncio
    async def test_recipients_are_split_and_trimmed(self):
        assert course_sync_alerts.alert_recipients(self._settings(" a@example.com, ,b@example.com ")) == [
            "a@example.com",
            "b@example.com",
        ]

    @pytest.mark.asyncio
    async def test_a_send_error_is_swallowed(self, monkeypatch):
        client = AsyncMock()
        client.send_email.side_effect = RuntimeError("ses down")
        session = MagicMock()
        session.client.return_value.__aenter__ = AsyncMock(return_value=client)
        session.client.return_value.__aexit__ = AsyncMock(return_value=False)
        monkeypatch.setattr(course_sync_alerts.aioboto3, "Session", MagicMock(return_value=session))

        assert await course_sync_alerts.send_failure_alert(_outcome(), self._settings("ops@example.com")) is False

    @pytest.mark.asyncio
    async def test_the_alert_names_the_run_and_the_error(self, monkeypatch):
        client = AsyncMock()
        session = MagicMock()
        session.client.return_value.__aenter__ = AsyncMock(return_value=client)
        session.client.return_value.__aexit__ = AsyncMock(return_value=False)
        monkeypatch.setattr(course_sync_alerts.aioboto3, "Session", MagicMock(return_value=session))

        sent = await course_sync_alerts.send_failure_alert(_outcome(status="rejected"), self._settings("ops@example.com"))

        assert sent is True
        kwargs = client.send_email.await_args.kwargs
        assert kwargs["Destination"] == {"ToAddresses": ["ops@example.com"]}
        assert "#7" in kwargs["Message"]["Subject"]["Data"]
        assert "被擋下" in kwargs["Message"]["Subject"]["Data"]
        assert "boom" in kwargs["Message"]["Body"]["Text"]["Data"]


class TestCli:
    @pytest.fixture
    def alert(self, monkeypatch) -> AsyncMock:
        sender = AsyncMock(return_value=True)
        monkeypatch.setattr(course_sync_alerts, "send_failure_alert", sender)
        return sender

    @pytest.mark.asyncio
    async def test_a_successful_import_exits_zero_without_alerting(self, sessions, snapshot, tmp_path, alert):
        path = tmp_path / "all.json"
        path.write_text(json.dumps(snapshot, ensure_ascii=False))

        assert await cli.run(["import", str(path), "--trigger", "scheduled"], sessions) == 0
        alert.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_an_unchanged_import_exits_zero(self, sessions, snapshot, tmp_path, alert):
        path = tmp_path / "all.json"
        path.write_text(json.dumps(snapshot, ensure_ascii=False))
        await cli.run(["import", str(path)], sessions)

        assert await cli.run(["import", str(path)], sessions) == 0
        alert.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_a_failed_import_exits_one_alerts_and_marks_notified(self, sessions, snapshot, tmp_path, alert):
        snapshot["data"]["semester"] = ""
        path = tmp_path / "all.json"
        path.write_text(json.dumps(snapshot, ensure_ascii=False))

        assert await cli.run(["import", str(path)], sessions) == 1
        outcome = alert.await_args.args[0]
        assert outcome.status == "failed"
        assert (await _run_row(sessions, outcome.run_id))["notified_at"] is not None

    @pytest.mark.asyncio
    async def test_an_alert_that_fails_to_send_leaves_notified_at_empty(self, sessions, tmp_path, alert):
        alert.return_value = False
        path = tmp_path / "all.json"
        path.write_text("{not json")

        assert await cli.run(["import", str(path)], sessions) == 1
        outcome = alert.await_args.args[0]
        run = await _run_row(sessions, outcome.run_id)
        assert run["stage"] == "import"
        assert "cannot read snapshot" in run["error_message"]
        assert run["notified_at"] is None

    @pytest.mark.asyncio
    async def test_report_failure_records_the_log_tail_and_alerts(self, sessions, tmp_path, alert):
        log = tmp_path / "fetch.log"
        log.write_text("noise\n" * 1000 + "Fatal error during update: ECONNRESET\n")

        code = await cli.run(
            ["report-failure", "--stage", "fetch", "--message", "fetcher exited 1", "--log-file", str(log), "--trigger", "scheduled"],
            sessions,
        )

        assert code == 0
        outcome = alert.await_args.args[0]
        run = await _run_row(sessions, outcome.run_id)
        assert run["stage"] == "fetch"
        assert run["trigger"] == "scheduled"
        assert run["error_message"].startswith("fetcher exited 1")
        assert run["error_message"].rstrip().endswith("ECONNRESET")
        assert run["notified_at"] is not None


@pytest.mark.slow
@pytest.mark.asyncio
async def test_a_full_snapshot_imports_and_then_reads_as_unchanged(sessions):
    raw = json.loads(NEW_SNAPSHOT.read_text())
    first = await import_snapshot(sessions, raw, trigger="scheduled")
    assert first.status == "succeeded"
    assert first.affected["courses"] == 2266

    again = await import_snapshot(sessions, raw, trigger="scheduled")
    assert again.status == "unchanged"


@pytest.mark.asyncio
async def test_concurrent_imports_do_not_both_apply(sessions, snapshot):
    results = await asyncio.gather(
        import_snapshot(sessions, copy.deepcopy(snapshot), trigger="scheduled"),
        import_snapshot(sessions, copy.deepcopy(snapshot), trigger="manual"),
    )

    assert sorted(r.status for r in results) == ["succeeded", "unchanged"]
