import logging
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.error_report import ErrorReport
from app.models.user import User
from app.repositories.error_report_repo import error_report_repo
from app.schemas.error_report import ErrorReportCreate, ErrorReportUpdate

logger = logging.getLogger(__name__)

_MAX_MESSAGE = 2000
_MAX_STACK = 8000
_MAX_TEXT = 500


def _clip(value: str | None, limit: int) -> str | None:
    if value is None:
        return None
    return value if len(value) <= limit else value[:limit]


def new_error_id() -> str:
    """Correlation id shared by a server 500 and any user report raised from it."""
    return uuid.uuid4().hex


class ErrorReportService:
    async def submit(
        self,
        db: AsyncSession,
        payload: ErrorReportCreate,
        *,
        user: User | None,
        user_agent: str | None,
    ) -> ErrorReport:
        """Store a report coming from the「傳送錯誤資訊」dialog."""
        error_id = payload.error_id or new_error_id()
        logger.info(
            "User error report received error_id=%s user_id=%s http_status=%s",
            error_id,
            user.id if user else None,
            payload.http_status,
        )
        return await error_report_repo.create(
            db,
            error_id=error_id,
            source="user",
            status="new",
            user_id=user.id if user else None,
            message=_clip(payload.message, _MAX_MESSAGE),
            stack=_clip(payload.stack, _MAX_STACK),
            user_description=payload.user_description,
            route=_clip(payload.route, _MAX_TEXT),
            api_path=_clip(payload.api_path, _MAX_TEXT),
            http_status=payload.http_status,
            user_agent=_clip(user_agent, _MAX_TEXT),
            app_version=payload.app_version,
        )

    async def record_server_error(
        self,
        db: AsyncSession,
        *,
        error_id: str,
        message: str,
        stack: str | None,
        api_path: str | None,
        http_status: int,
        user_agent: str | None,
    ) -> None:
        """Persist an unhandled backend exception so /admin-console sees it without a user report."""
        await error_report_repo.create(
            db,
            error_id=error_id,
            source="server",
            status="new",
            user_id=None,
            message=_clip(message, _MAX_MESSAGE) or "Unhandled server error",
            stack=_clip(stack, _MAX_STACK),
            api_path=_clip(api_path, _MAX_TEXT),
            http_status=http_status,
            user_agent=_clip(user_agent, _MAX_TEXT),
        )

    async def list_reports(
        self,
        db: AsyncSession,
        *,
        report_status: str | None,
        source: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[ErrorReport], int]:
        return await error_report_repo.list_page(
            db,
            status=report_status,
            source=source,
            limit=limit,
            offset=offset,
        )

    async def get_report(self, db: AsyncSession, report_id: uuid.UUID) -> ErrorReport:
        report = await error_report_repo.get_by_id(db, report_id)
        if report is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Error report not found")
        return report

    async def update_report(
        self,
        db: AsyncSession,
        report_id: uuid.UUID,
        payload: ErrorReportUpdate,
    ) -> ErrorReport:
        report = await self.get_report(db, report_id)
        if payload.status is not None:
            report.status = payload.status
            report.resolved_at = datetime.now(UTC) if payload.status == "resolved" else None
        if payload.admin_note is not None:
            report.admin_note = payload.admin_note
        await db.flush()
        logger.info("Error report updated id=%s status=%s", report.id, report.status)
        return report

    async def status_counts(self, db: AsyncSession) -> dict[str, int]:
        return await error_report_repo.count_by_status(db)


error_report_service = ErrorReportService()
