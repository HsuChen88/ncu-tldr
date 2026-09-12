from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.schemas.system_maintenance import MaintenanceStatus
from app.services.system_maintenance_service import system_maintenance_service

router = APIRouter()


@router.get("", response_model=MaintenanceStatus, response_model_by_alias=True)
async def get_maintenance_status(db: AsyncSession = Depends(get_db)) -> MaintenanceStatus:
    return await system_maintenance_service.status(db)
