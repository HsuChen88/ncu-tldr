import logging
from uuid import UUID

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token
from app.db.deps import get_db
from app.models.user import User
from app.repositories.user_repo import user_repo

logger = logging.getLogger(__name__)


async def get_current_user(
    access_token: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> User:
    if access_token is None:
        logger.debug("Authentication failed: missing access token")
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    try:
        user_id = UUID(decode_access_token(access_token))
    except Exception as err:
        logger.info("Authentication failed: invalid or expired access token")
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from err
    user = await user_repo.get_by_id(db, user_id)
    if user is None:
        logger.warning("Authentication failed: user not found for token subject")
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    logger.debug("Authenticated user_id=%s", user.id)
    return user


async def get_current_admin(current_user: User = Depends(get_current_user)) -> User:
    """Gate for /api/v1/admin/* — the caller must be a logged-in user flagged as admin."""
    if not current_user.is_admin:
        logger.warning("Admin authorization denied user_id=%s", current_user.id)
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin privileges required")
    logger.debug("Admin authorized user_id=%s", current_user.id)
    return current_user


async def get_optional_user(
    access_token: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> User | None:
    if access_token is None:
        logger.debug("Optional authentication skipped: no access token")
        return None
    try:
        user_id = UUID(decode_access_token(access_token))
        user = await user_repo.get_by_id(db, user_id)
        if user is None:
            logger.debug("Optional authentication failed: user not found")
        return user
    except Exception:
        logger.debug("Optional authentication failed: invalid token")
        return None
