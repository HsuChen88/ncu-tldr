import logging
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.course_sync_run import SYNC_RUN_SUCCESS_STATUSES, CourseSyncRun

logger = logging.getLogger(__name__)


class CourseSyncRunRepository:
    async def get_by_job_id(self, db: AsyncSession, job_id: str) -> CourseSyncRun | None:
        logger.debug("Get course sync run job_id=%s", job_id)
        result = await db.execute(select(CourseSyncRun).where(CourseSyncRun.job_id == job_id))
        return result.scalars().first()

    async def list_recent(self, db: AsyncSession, *, limit: int, offset: int) -> tuple[list[CourseSyncRun], int]:
        logger.debug("List course sync runs limit=%s offset=%s", limit, offset)
        rows = await db.execute(
            select(CourseSyncRun).order_by(CourseSyncRun.started_at.desc(), CourseSyncRun.id.desc()).limit(limit).offset(offset)
        )
        total = await db.scalar(select(func.count()).select_from(CourseSyncRun))
        return list(rows.scalars().all()), total or 0

    async def last_success_at(self, db: AsyncSession) -> datetime | None:
        return await db.scalar(
            select(func.max(CourseSyncRun.finished_at)).where(
                CourseSyncRun.status.in_(SYNC_RUN_SUCCESS_STATUSES),
                CourseSyncRun.stage == "import",
            )
        )


course_sync_run_repo = CourseSyncRunRepository()
