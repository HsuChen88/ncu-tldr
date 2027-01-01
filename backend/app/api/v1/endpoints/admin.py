import logging
import uuid

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.deps import get_db
from app.deps.arq import ArqDep
from app.deps.auth import get_current_admin
from app.models.user import User
from app.repositories.course_sync_run_repo import course_sync_run_repo
from app.schemas.course_sync import CourseSyncRunPage, SyncRunOut
from app.schemas.error_report import (
    ErrorReportOut,
    ErrorReportPage,
    ErrorReportSource,
    ErrorReportStatus,
    ErrorReportUpdate,
)
from app.schemas.system_maintenance import MaintenanceSettings, MaintenanceUpdate
from app.services.course_sync_admin_service import course_sync_admin_service
from app.services.error_report_service import error_report_service
from app.services.system_maintenance_service import system_maintenance_service

router = APIRouter(tags=["admin"])
logger = logging.getLogger(__name__)


def verify_sync_secret_key(x_sync_secret_key: str = Header(...)):
    if x_sync_secret_key != get_settings().x_sync_secret_key:
        logger.warning("Admin sync auth failed: invalid x-sync-secret-key")
        raise HTTPException(status_code=401, detail="Unauthorized: Invalid Key")
    logger.debug("Admin sync auth succeeded")


@router.get("/maintenance", response_model=MaintenanceSettings, response_model_by_alias=True)
async def get_maintenance_settings(
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
) -> MaintenanceSettings:
    return await system_maintenance_service.settings(db)


@router.put("/maintenance", response_model=MaintenanceSettings, response_model_by_alias=True)
async def update_maintenance_settings(
    payload: MaintenanceUpdate,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
) -> MaintenanceSettings:
    logger.info("Maintenance mode changed admin_id=%s mode=%s", admin.id, payload.mode)
    return await system_maintenance_service.update(db, payload, admin.id)


@router.post("/sync", status_code=202, dependencies=[Depends(verify_sync_secret_key)])
async def sync_courses(arq: ArqDep, payload: dict = Body(...)):
    logger.info("Sync courses endpoint enqueuing background job")
    job = await arq.enqueue_job("sync_courses_task", payload)
    job_id = job.job_id if job else None
    logger.info("sync_courses_task enqueued job_id=%s", job_id)
    return {"status": "accepted", "message": "Job queued", "job_id": job_id}


@router.get("/sync/{job_id}", response_model=SyncRunOut, dependencies=[Depends(verify_sync_secret_key)])
async def get_sync_run(job_id: str, db: AsyncSession = Depends(get_db)):
    """Report the outcome of one sync.

    POST only returns 202, so without this the scheduled action has no way to tell a
    successful sync from a failed one. A job the worker has not picked up yet has no row
    and reports "queued" rather than 404 — the caller polls until the status is terminal.
    """
    logger.debug("Get sync run endpoint job_id=%s", job_id)
    run = await course_sync_run_repo.get_by_job_id(db, job_id)
    if run is None:
        return SyncRunOut(job_id=job_id, status="queued")
    return SyncRunOut.model_validate(run)


@router.get("/course-sync/runs", response_model=CourseSyncRunPage, response_model_by_alias=True)
async def list_course_sync_runs(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    """Newest-first course sync runs, with whether the data is as fresh as scheduled."""
    logger.debug("List course sync runs endpoint admin_id=%s", admin.id)
    return await course_sync_admin_service.list_runs(db, limit=limit, offset=offset)


@router.get("/error-reports", response_model=ErrorReportPage)
async def list_error_reports(
    status: ErrorReportStatus | None = Query(default=None),
    source: ErrorReportSource | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    """Newest-first page of user reports and automatic server-error records."""
    logger.debug("List error reports endpoint admin_id=%s status=%s", admin.id, status)
    items, total = await error_report_service.list_reports(
        db,
        report_status=status,
        source=source,
        limit=limit,
        offset=offset,
    )
    return ErrorReportPage(
        items=[ErrorReportOut.model_validate(item) for item in items],
        total=total,
    )


@router.get("/error-reports/stats", response_model=dict[str, int])
async def error_report_stats(
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    logger.debug("Error report stats endpoint admin_id=%s", admin.id)
    return await error_report_service.status_counts(db)


@router.get("/error-reports/{report_id}", response_model=ErrorReportOut)
async def get_error_report(
    report_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    logger.debug("Get error report endpoint admin_id=%s report_id=%s", admin.id, report_id)
    return ErrorReportOut.model_validate(await error_report_service.get_report(db, report_id))


@router.patch("/error-reports/{report_id}", response_model=ErrorReportOut)
async def update_error_report(
    report_id: uuid.UUID,
    payload: ErrorReportUpdate,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    logger.info("Update error report admin_id=%s report_id=%s", admin.id, report_id)
    report = await error_report_service.update_report(db, report_id, payload)
    return ErrorReportOut.model_validate(report)
