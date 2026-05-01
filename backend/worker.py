import logging

from arq import cron
from arq.connections import RedisSettings

from app.config import get_settings
from app.core.app_logging import setup_logging
from app.db.session import engine
from app.tasks.course_tasks import sync_courses_task
from app.tasks.email_tasks import send_verification_email_task
from app.tasks.maintenance_tasks import cleanup_expired_tokens_task

settings = get_settings()
setup_logging(settings)
logger = logging.getLogger(__name__)

ARQ_RESULT_KEY_PREFIX = b"arq:job_result:"


async def startup(ctx: dict) -> None:
    logger.info("Arq worker starting up")


async def shutdown(ctx: dict) -> None:
    logger.info("Arq worker shutting down")
    await engine.dispose()


class WorkerSettings:
    functions = [
        send_verification_email_task,
        sync_courses_task,
        cleanup_expired_tokens_task,
    ]
    cron_jobs = [
        cron(
            cleanup_expired_tokens_task,
            hour={0},
            minute={0},
            unique=True,
        ),
    ]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    queue_name = settings.arq_queue_name
    result_key_prefix = ARQ_RESULT_KEY_PREFIX
    max_jobs = settings.arq_max_jobs
    job_timeout = settings.arq_job_timeout
    keep_result = settings.arq_keep_result
    retry_jobs = True
    max_tries = 3
    health_check_interval = 60
    on_startup = startup
    on_shutdown = shutdown
