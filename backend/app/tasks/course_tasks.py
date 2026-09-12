import json
import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import async_session
from app.services.sync_courses import generate_course_sync_sql, parse_snapshot_timestamp

logger = logging.getLogger(__name__)


class StaleSnapshotError(Exception):
    """The payload describes a semester older than the one already stored."""


async def _record_run(
    db: AsyncSession,
    job_id: str,
    *,
    status: str,
    semester: str | None,
    meta: dict[str, Any],
    affected: dict[str, int] | None = None,
    error_message: str | None = None,
) -> None:
    """Write the outcome of one sync attempt.

    Upserted on job_id so a retry overwrites its own earlier attempt instead of leaving
    several rows for one job. Arq retries up to three times.
    """
    await db.execute(
        text(
            "INSERT INTO course_sync_runs (\n"
            "  job_id, semester, source_version, source_updated_at, status, affected,\n"
            "  error_message, started_at, finished_at\n"
            ")\n"
            "VALUES (\n"
            "  :job_id, :semester, :source_version, CAST(:source_updated_at AS timestamptz),\n"
            "  :status, CAST(:affected AS jsonb), :error_message, now(),\n"
            "  CASE WHEN :status = 'running' THEN NULL ELSE now() END\n"
            ")\n"
            "ON CONFLICT (job_id) DO UPDATE SET\n"
            "  semester = EXCLUDED.semester,\n"
            "  source_version = EXCLUDED.source_version,\n"
            "  source_updated_at = EXCLUDED.source_updated_at,\n"
            "  status = EXCLUDED.status,\n"
            "  affected = EXCLUDED.affected,\n"
            "  error_message = EXCLUDED.error_message,\n"
            "  finished_at = EXCLUDED.finished_at"
        ),
        {
            "job_id": job_id,
            "semester": semester,
            "source_version": meta.get("version"),
            "source_updated_at": parse_snapshot_timestamp(meta.get("updatedAt")),
            "status": status,
            "affected": _as_json(affected or {}),
            "error_message": error_message,
        },
    )


def _as_json(value: dict[str, int]) -> str:
    return json.dumps(value, ensure_ascii=False)


async def _assert_not_stale(db: AsyncSession, semester: str) -> None:
    """Refuse a snapshot older than what is already stored.

    Course rows hold the latest snapshot of every field, so replaying an old file would
    roll back class times, credits and syllabus together, not just last_semester — a
    per-column GREATEST would not cover it. Semester strings sort chronologically while the
    academic year stays three digits.
    """
    stored = (await db.execute(text("SELECT max(last_semester) FROM courses"))).scalar()
    if stored and semester < stored:
        raise StaleSnapshotError(f"snapshot semester {semester!r} is older than stored {stored!r}")


async def sync_courses_task(ctx: dict, raw_json: dict) -> dict:
    attempt = ctx.get("job_try", 1)
    job_id = str(ctx.get("job_id") or "")
    data = raw_json.get("data", raw_json)
    meta = raw_json.get("meta", {}) or {}
    semester = str(data.get("semester") or "").strip() or None

    logger.info("sync_courses_task started attempt=%d job_id=%s semester=%s", attempt, job_id, semester)

    # The guard and its record commit on their own, so a rejection survives even though no
    # course data is written.
    async with async_session() as db, db.begin():
        if semester:
            try:
                await _assert_not_stale(db, semester)
            except StaleSnapshotError as exc:
                logger.error("sync_courses_task rejected job_id=%s: %s", job_id, exc)
                await _record_run(db, job_id, status="rejected", semester=semester, meta=meta, error_message=str(exc))
                return {"status": "rejected", "reason": str(exc)}
        await _record_run(db, job_id, status="running", semester=semester, meta=meta)

    affected: dict[str, int] = {}
    try:
        statements = generate_course_sync_sql(raw_json)
        logger.debug("sync_courses_task generated statement_count=%d", len(statements))

        started = datetime.now(UTC)
        async with async_session() as db, db.begin():
            for statement in statements:
                result = await db.execute(text(statement.sql), statement.params)
                if not statement.table:
                    continue
                key = statement.table if statement.operation == "write" else f"{statement.table}_deleted"
                affected[key] = affected.get(key, 0) + (result.rowcount or 0)
        elapsed = (datetime.now(UTC) - started).total_seconds()
    except Exception as exc:
        logger.exception("sync_courses_task failed job_id=%s", job_id)
        async with async_session() as db, db.begin():
            await _record_run(db, job_id, status="failed", semester=semester, meta=meta, error_message=str(exc)[:2000])
        raise

    async with async_session() as db, db.begin():
        await _record_run(db, job_id, status="succeeded", semester=semester, meta=meta, affected=affected)

    logger.info(
        "sync_courses_task completed job_id=%s semester=%s statements=%d elapsed=%.2fs",
        job_id,
        semester,
        len(statements),
        elapsed,
    )
    return {"status": "succeeded", "semester": semester, "affected": affected}
