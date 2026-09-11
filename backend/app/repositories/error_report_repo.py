import logging
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.error_report import ErrorReport

logger = logging.getLogger(__name__)


class ErrorReportRepository:
    async def create(self, db: AsyncSession, **fields) -> ErrorReport:
        report = ErrorReport(**fields)
        db.add(report)
        await db.flush()
        await db.refresh(report)
        logger.info(
            "Error report stored id=%s error_id=%s source=%s",
            report.id,
            report.error_id,
            report.source,
        )
        return report

    async def get_by_id(self, db: AsyncSession, report_id: uuid.UUID) -> ErrorReport | None:
        report = await db.get(ErrorReport, report_id)
        if report is None:
            logger.warning("Error report not found id=%s", report_id)
        return report

    async def list_page(
        self,
        db: AsyncSession,
        *,
        status: str | None = None,
        source: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ErrorReport], int]:
        """Return one page of reports, newest first, plus the total row count."""
        logger.debug(
            "List error reports status=%s source=%s limit=%s offset=%s",
            status,
            source,
            limit,
            offset,
        )
        filters = []
        if status is not None:
            filters.append(ErrorReport.status == status)
        if source is not None:
            filters.append(ErrorReport.source == source)

        total = await db.scalar(select(func.count()).select_from(ErrorReport).where(*filters)) or 0
        result = await db.execute(select(ErrorReport).where(*filters).order_by(ErrorReport.created_at.desc()).limit(limit).offset(offset))
        return list(result.scalars().all()), total

    async def count_by_status(self, db: AsyncSession) -> dict[str, int]:
        result = await db.execute(select(ErrorReport.status, func.count()).group_by(ErrorReport.status))
        return dict(result.all())  # type: ignore[arg-type]


error_report_repo = ErrorReportRepository()
