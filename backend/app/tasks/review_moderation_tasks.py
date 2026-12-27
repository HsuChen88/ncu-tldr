import logging

from app.db.session import async_session
from app.services.review_moderation_service import process_moderation_job, recover_moderation_jobs

logger = logging.getLogger(__name__)


async def moderate_review_task(ctx: dict, job_id: int) -> None:
    await process_moderation_job(async_session, job_id, ctx["jev_reviewer"], ctx["redis"])


async def recover_review_moderation_jobs_task(ctx: dict) -> dict:
    return await recover_moderation_jobs(async_session, ctx["redis"])
