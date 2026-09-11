import logging

from fastapi import APIRouter, Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.deps.auth import get_optional_user
from app.models.user import User
from app.schemas.error_report import ErrorReportCreate, ErrorReportCreated
from app.services.error_report_service import error_report_service

router = APIRouter(tags=["error-reports"])
logger = logging.getLogger(__name__)


@router.post("", response_model=ErrorReportCreated, status_code=201)
async def submit_error_report(
    payload: ErrorReportCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
    user_agent: str | None = Header(default=None),
):
    """Receive a「傳送錯誤資訊」submission. Open to guests — errors hit logged-out users too."""
    logger.debug("Submit error report endpoint called authenticated=%s", current_user is not None)
    report = await error_report_service.submit(
        db,
        payload,
        user=current_user,
        user_agent=user_agent,
    )
    return ErrorReportCreated.model_validate(report)
