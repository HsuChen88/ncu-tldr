from datetime import UTC, datetime
from uuid import UUID

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.security import decode_access_token
from app.db.session import async_session
from app.models.user import User
from app.repositories.system_maintenance_repo import system_maintenance_repo
from app.services.system_maintenance_service import maintenance_is_active

ALLOWED_PATHS = {
    "/api/v1/maintenance",
    "/api/v1/auth/login",
    "/api/v1/auth/refresh",
    "/api/v1/auth/logout",
    "/api/v1/auth/me",
}


class MaintenanceMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if not path.startswith("/api/v1/") or path in ALLOWED_PATHS or path.startswith("/api/v1/admin/"):
            return await call_next(request)

        blocked = False
        async with async_session() as db:
            policy = await system_maintenance_repo.get(db)
            if maintenance_is_active(policy, datetime.now(UTC)):
                blocked = True
                token = request.cookies.get("access_token")
                if token:
                    try:
                        user_id = UUID(decode_access_token(token))
                    except Exception:
                        user_id = None
                    if user_id is not None:
                        user = await db.get(User, user_id)
                        if user is not None and user.is_admin:
                            blocked = False
        if blocked:
            return JSONResponse(
                status_code=503,
                content={"detail": "系統維護中，請稍後再試。", "code": "SYSTEM_MAINTENANCE"},
                headers={"Retry-After": "60"},
            )
        return await call_next(request)
