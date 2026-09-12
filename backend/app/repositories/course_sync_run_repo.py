import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.course_sync_run import CourseSyncRun

logger = logging.getLogger(__name__)


class CourseSyncRunRepository:
    async def get_by_job_id(self, db: AsyncSession, job_id: str) -> CourseSyncRun | None:
        logger.debug("Get course sync run job_id=%s", job_id)
        result = await db.execute(select(CourseSyncRun).where(CourseSyncRun.job_id == job_id))
        return result.scalars().first()


course_sync_run_repo = CourseSyncRunRepository()
