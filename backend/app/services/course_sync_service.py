"""Import one course snapshot and record the outcome. See ADR 0003.

PostgreSQL is the whole story of a sync: the snapshot is archived and a ``running`` run
is committed before any course data is touched, so a crash leaves a visible record
instead of nothing. The write itself, the stale-snapshot guard and the "already applied"
check share one transaction under an advisory lock, so two overlapping imports cannot
interleave or both decide they are the newest.

Nothing here retries. Invalid and stale snapshots are permanent failures; a transient
database error fails the run, raises an alert, and the next scheduled run tries again.
"""

import hashlib
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.course_sync_run import SYNC_RUN_SUCCESS_STATUSES
from app.services.sync_courses import generate_course_sync_sql, parse_snapshot_timestamp

logger = logging.getLogger(__name__)

SessionFactory = Callable[[], AsyncSession]

# Arbitrary but fixed: every importer must contend for the same key.
_SYNC_LOCK_KEY = 0x4E4355_5359  # "NCU" "SY"
# A sync takes seconds. A run still "running" after this was left by a killed process.
_ABANDONED_AFTER = "1 hour"
_MAX_ERROR_LENGTH = 2000
_FAILED_STATUSES = ("failed", "rejected")


@dataclass(frozen=True)
class SyncOutcome:
    run_id: int
    status: str
    stage: str
    semester: str | None = None
    affected: dict[str, int] = field(default_factory=dict)
    error_message: str | None = None

    @property
    def failed(self) -> bool:
        return self.status in _FAILED_STATUSES


def snapshot_digest(raw: dict[str, Any]) -> str:
    """Content hash of a snapshot's ``data`` object.

    ``meta`` is excluded: ``updatedAt`` changes on every fetch, so including it would make
    every day's identical courses look new.
    """
    canonical = json.dumps(raw.get("data"), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _truncate(message: str) -> str:
    return message if len(message) <= _MAX_ERROR_LENGTH else message[: _MAX_ERROR_LENGTH - 1] + "…"


async def record_failure(session_factory: SessionFactory, *, stage: str, trigger: str, message: str) -> SyncOutcome:
    """Record a run that failed before a snapshot could be read.

    Covers the fetcher exiting non-zero and an unreadable file: without a row, the admin
    console could not tell a broken scraper from a timer that never fired.
    """
    error = _truncate(message.strip() or f"{stage} stage failed without output")
    async with session_factory() as db, db.begin():
        run_id = await db.scalar(
            text(
                "INSERT INTO course_sync_runs (stage, trigger, status, error_message, started_at, finished_at)\n"
                "VALUES (:stage, :trigger, 'failed', :error, now(), now())\n"
                "RETURNING id"
            ),
            {"stage": stage, "trigger": trigger, "error": error},
        )
    logger.error("Course sync %s stage failed run_id=%s", stage, run_id)
    return SyncOutcome(run_id=run_id, status="failed", stage=stage, error_message=error)


async def import_snapshot(session_factory: SessionFactory, raw: Any, *, trigger: str) -> SyncOutcome:
    """Archive ``raw``, then make it the current course data unless it is stale or already applied."""
    if not isinstance(raw, dict) or not isinstance(raw.get("data"), dict):
        return await record_failure(
            session_factory, stage="import", trigger=trigger, message="snapshot is not an object with a data object"
        )

    data = raw["data"]
    meta = raw.get("meta") if isinstance(raw.get("meta"), dict) else {}
    semester = str(data.get("semester") or "").strip() or None
    source = {
        "semester": semester,
        "source_version": meta.get("version"),
        "source_updated_at": parse_snapshot_timestamp(meta.get("updatedAt")),
    }

    async with session_factory() as db, db.begin():
        snapshot_id = await _archive(db, raw, source)
        run_id = await db.scalar(
            text(
                "INSERT INTO course_sync_runs (\n"
                "  snapshot_id, stage, trigger, semester, source_version, source_updated_at, status, started_at\n"
                ")\n"
                "VALUES (:snapshot_id, 'import', :trigger, :semester, :source_version, :source_updated_at, 'running', now())\n"
                "RETURNING id"
            ),
            {"snapshot_id": snapshot_id, "trigger": trigger, **source},
        )
    logger.info("Course sync started run_id=%s snapshot_id=%s semester=%s", run_id, snapshot_id, semester)

    def outcome(status: str, **kwargs: Any) -> SyncOutcome:
        return SyncOutcome(run_id=run_id, status=status, stage="import", semester=semester, **kwargs)

    try:
        statements = generate_course_sync_sql(raw)
    except ValueError as exc:
        return await _finish(session_factory, outcome("failed", error_message=_truncate(str(exc))))

    try:
        async with session_factory() as db, db.begin():
            await db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _SYNC_LOCK_KEY})
            await _sweep_abandoned(db, run_id)

            stored = await db.scalar(text("SELECT max(last_semester) FROM courses"))
            # Semester strings sort chronologically while the academic year stays three digits.
            if semester and stored and semester < stored:
                result = outcome("rejected", error_message=f"snapshot semester {semester!r} is older than stored {stored!r}")
                await _write_result(db, result)
                return _logged(result)

            if await _last_applied_snapshot(db, run_id) == snapshot_id:
                result = outcome("unchanged")
                await _write_result(db, result)
                return _logged(result)

            affected: dict[str, int] = {}
            for statement in statements:
                executed = await db.execute(text(statement.sql), statement.params)
                if statement.table:
                    key = statement.table if statement.operation == "write" else f"{statement.table}_deleted"
                    affected[key] = affected.get(key, 0) + (executed.rowcount or 0)
            result = outcome("succeeded", affected=affected)
            await _write_result(db, result)
        return _logged(result)
    except Exception as exc:
        logger.exception("Course sync failed run_id=%s", run_id)
        return await _finish(session_factory, outcome("failed", error_message=_truncate(f"{type(exc).__name__}: {exc}")))


async def mark_notified(session_factory: SessionFactory, run_id: int) -> None:
    async with session_factory() as db, db.begin():
        await db.execute(text("UPDATE course_sync_runs SET notified_at = now() WHERE id = :id"), {"id": run_id})


async def _archive(db: AsyncSession, raw: dict[str, Any], source: dict[str, Any]) -> int:
    digest = snapshot_digest(raw)
    snapshot_id = await db.scalar(
        text(
            "INSERT INTO course_sync_snapshots (content_sha256, semester, source_version, source_updated_at, payload)\n"
            "VALUES (:digest, :semester, :source_version, :source_updated_at, CAST(:payload AS jsonb))\n"
            "ON CONFLICT (content_sha256) DO NOTHING\n"
            "RETURNING id"
        ),
        {"digest": digest, "payload": json.dumps(raw, ensure_ascii=False), **source},
    )
    if snapshot_id is None:
        snapshot_id = await db.scalar(
            text("SELECT id FROM course_sync_snapshots WHERE content_sha256 = :digest"),
            {"digest": digest},
        )
    return snapshot_id


async def _sweep_abandoned(db: AsyncSession, current_run_id: int) -> None:
    """Close runs whose process died mid-sync.

    Safe under the lock: a live importer either holds it (and is this one) or is waiting
    for it, and a waiting run is minutes old at most.
    """
    await db.execute(
        text(
            "UPDATE course_sync_runs\n"
            "SET status = 'failed', finished_at = now(),\n"
            "    error_message = 'abandoned: the process exited before recording a result'\n"
            f"WHERE status = 'running' AND id <> :id AND started_at < now() - interval '{_ABANDONED_AFTER}'"
        ),
        {"id": current_run_id},
    )


async def _last_applied_snapshot(db: AsyncSession, current_run_id: int) -> int | None:
    return await db.scalar(
        text(
            "SELECT snapshot_id FROM course_sync_runs\n"
            "WHERE status = ANY(:statuses) AND stage = 'import' AND id <> :id\n"
            "ORDER BY finished_at DESC NULLS LAST, id DESC\n"
            "LIMIT 1"
        ),
        {"statuses": list(SYNC_RUN_SUCCESS_STATUSES), "id": current_run_id},
    )


async def _write_result(db: AsyncSession, result: SyncOutcome) -> None:
    await db.execute(
        text(
            "UPDATE course_sync_runs\n"
            "SET status = :status, affected = CAST(:affected AS jsonb), error_message = :error, finished_at = now()\n"
            "WHERE id = :id"
        ),
        {
            "id": result.run_id,
            "status": result.status,
            "affected": json.dumps(result.affected),
            "error": result.error_message,
        },
    )


async def _finish(session_factory: SessionFactory, result: SyncOutcome) -> SyncOutcome:
    async with session_factory() as db, db.begin():
        await _write_result(db, result)
    return _logged(result)


def _logged(result: SyncOutcome) -> SyncOutcome:
    log = logger.error if result.failed else logger.info
    log(
        "Course sync finished run_id=%s status=%s semester=%s affected=%s error=%s",
        result.run_id,
        result.status,
        result.semester,
        result.affected,
        result.error_message,
    )
    return result
