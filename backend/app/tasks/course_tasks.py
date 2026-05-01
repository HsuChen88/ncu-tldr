import logging

from sqlalchemy import text

from app.db.session import async_session
from app.services.sync_courses import generate_course_sync_sql

logger = logging.getLogger(__name__)


async def sync_courses_task(ctx: dict, raw_json: dict) -> dict:
    attempt = ctx.get("job_try", 1)
    logger.info("sync_courses_task started attempt=%d", attempt)

    sql_scripts = generate_course_sync_sql(raw_json)
    logger.debug("sync_courses_task generated sql_count=%d", len(sql_scripts))

    async with async_session() as db, db.begin():
        for sql in sql_scripts:
            await db.execute(text(sql))

    logger.info("sync_courses_task completed sql_count=%d", len(sql_scripts))
    return {"sql_count": len(sql_scripts)}
