"""Global backend exception handling.

Every unhandled exception and every 5xx `HTTPException` gets a correlation id, is written
to `error_reports` as a `server` row, and is returned to the browser as a stable JSON body
containing that id. The frontend shows its「傳送錯誤資訊」dialog and sends the same id back,
so /admin-console can line the user's report up with the server-side stack trace.
"""

import logging
import traceback

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.db.session import async_session
from app.services.error_report_service import error_report_service, new_error_id

logger = logging.getLogger(__name__)

#: Never leak an internal exception message to the browser.
GENERIC_500_DETAIL = "伺服器發生未預期的錯誤，請稍後再試"


def _endpoint(request: Request) -> str:
    return f"{request.method} {request.url.path}"


async def _persist_server_error(
    request: Request,
    *,
    error_id: str,
    message: str,
    stack: str | None,
    http_status: int,
) -> None:
    """Best-effort record on a fresh session — the request's session is already rolled back."""
    try:
        async with async_session() as session:
            await error_report_service.record_server_error(
                session,
                error_id=error_id,
                message=message,
                stack=stack,
                api_path=_endpoint(request),
                http_status=http_status,
                user_agent=request.headers.get("user-agent"),
            )
            await session.commit()
    except Exception:
        # A failing error recorder must never replace the error the user actually hit.
        logger.exception("Failed to persist server error report error_id=%s", error_id)


def _error_response(status_code: int, detail: str, error_id: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"detail": detail, "errorId": error_id},
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Wire the handlers onto `app`.

    Call this *before* `add_middleware(CORSMiddleware, ...)`: Starlette runs the
    most recently added middleware outermost, so CORS must wrap this one for the
    error response to carry CORS headers in cross-origin local development.
    """

    @app.middleware("http")
    async def capture_unhandled_exceptions(request: Request, call_next) -> Response:
        try:
            return await call_next(request)
        except Exception as exc:
            error_id = new_error_id()
            logger.exception(
                "Unhandled exception error_id=%s endpoint=%s",
                error_id,
                _endpoint(request),
            )
            await _persist_server_error(
                request,
                error_id=error_id,
                message=f"{type(exc).__name__}: {exc}",
                stack="".join(traceback.format_exception(type(exc), exc, exc.__traceback__)),
                http_status=500,
            )
            return _error_response(500, GENERIC_500_DETAIL, error_id)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> Response:
        detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        if exc.status_code < 500:
            return JSONResponse(
                status_code=exc.status_code,
                content={"detail": detail},
                headers=getattr(exc, "headers", None),
            )

        error_id = new_error_id()
        logger.error(
            "Server HTTPException error_id=%s status=%s endpoint=%s",
            error_id,
            exc.status_code,
            _endpoint(request),
        )
        await _persist_server_error(
            request,
            error_id=error_id,
            message=f"HTTPException {exc.status_code}: {detail}",
            stack=None,
            http_status=exc.status_code,
        )
        return _error_response(exc.status_code, GENERIC_500_DETAIL, error_id)

    logger.debug("Global exception handlers registered")
