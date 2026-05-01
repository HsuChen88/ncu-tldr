import logging

from fastapi import APIRouter, Body, Depends, Header, HTTPException

from app.config import get_settings
from app.deps.arq import ArqDep

router = APIRouter(tags=["admin"])
logger = logging.getLogger(__name__)


def verify_sync_secret_key(x_sync_secret_key: str = Header(...)):
    if x_sync_secret_key != get_settings().x_sync_secret_key:
        logger.warning("Admin sync auth failed: invalid x-sync-secret-key")
        raise HTTPException(status_code=401, detail="Unauthorized: Invalid Key")
    logger.debug("Admin sync auth succeeded")


@router.post("/sync", status_code=202, dependencies=[Depends(verify_sync_secret_key)])
async def sync_courses(arq: ArqDep, payload: dict = Body(...)):
    logger.info("Sync courses endpoint enqueuing background job")
    job = await arq.enqueue_job("sync_courses_task", payload)
    job_id = job.job_id if job else None
    logger.info("sync_courses_task enqueued job_id=%s", job_id)
    return {"status": "accepted", "message": "Job queued", "job_id": job_id}
