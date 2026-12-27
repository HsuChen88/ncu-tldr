import logging

from arq import cron
from arq.connections import RedisSettings

from app.config import get_settings
from app.core.app_logging import setup_logging
from app.db.session import engine
from app.services.jev.client import get_jev_reviewer
from app.tasks.review_moderation_tasks import moderate_review_task, recover_review_moderation_jobs_task

settings = get_settings()
setup_logging(settings)
logger = logging.getLogger(__name__)


async def startup(ctx: dict) -> None:
    ctx["jev_reviewer"] = get_jev_reviewer(settings)
    logger.info("AI worker starting up")


async def shutdown(ctx: dict) -> None:
    logger.info("AI worker shutting down")
    aclose = getattr(ctx.get("jev_reviewer"), "aclose", None)
    if aclose is not None:
        await aclose()
    await engine.dispose()


class AiWorkerSettings:
    functions = [moderate_review_task]
    cron_jobs = [
        cron(
            recover_review_moderation_jobs_task,
            minute=set(range(0, 60, 5)),
            unique=True,
        ),
    ]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    queue_name = settings.ai_arq_queue_name
    max_jobs = settings.ai_worker_max_jobs
    job_timeout = settings.ai_job_timeout_seconds
    keep_result = 0
    retry_jobs = False
    max_tries = 1
    health_check_interval = 60
    on_startup = startup
    on_shutdown = shutdown
