import logging

from app.db.session import async_session
from app.repositories.refresh_token_repo import refresh_token_repo

logger = logging.getLogger(__name__)


async def cleanup_expired_tokens_task(ctx: dict) -> dict:
    async with async_session() as db, db.begin():
        count = await refresh_token_repo.delete_expired(db)
    logger.info("cleanup_expired_tokens_task deleted count=%d", count)
    return {"deleted": count}
