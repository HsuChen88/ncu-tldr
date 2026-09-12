from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.system_maintenance import SystemMaintenance
from app.repositories.system_maintenance_repo import system_maintenance_repo
from app.schemas.system_maintenance import MaintenanceSettings, MaintenanceStatus, MaintenanceUpdate


def maintenance_is_active(policy: SystemMaintenance | None, now: datetime) -> bool:
    if policy is None or policy.mode == "off":
        return False
    if policy.mode == "manual":
        return True
    return policy.starts_at is not None and policy.ends_at is not None and policy.starts_at <= now < policy.ends_at


class SystemMaintenanceService:
    async def status(self, db: AsyncSession) -> MaintenanceStatus:
        policy = await system_maintenance_repo.get(db)
        return self._status(policy)

    async def settings(self, db: AsyncSession) -> MaintenanceSettings:
        policy = await system_maintenance_repo.get(db)
        status = self._status(policy)
        return MaintenanceSettings(
            **status.model_dump(),
            updatedAt=policy.updated_at if policy else None,
            updatedBy=policy.updated_by if policy else None,
        )

    async def update(self, db: AsyncSession, payload: MaintenanceUpdate, admin_id: UUID) -> MaintenanceSettings:
        policy = await system_maintenance_repo.get_for_update(db)
        policy.mode = payload.mode
        policy.starts_at = payload.starts_at
        policy.ends_at = payload.ends_at
        policy.updated_by = admin_id
        policy.updated_at = datetime.now(UTC)
        await db.flush()
        return await self.settings(db)

    @staticmethod
    def _status(policy: SystemMaintenance | None) -> MaintenanceStatus:
        return MaintenanceStatus(
            mode=policy.mode if policy else "off",
            active=maintenance_is_active(policy, datetime.now(UTC)),
            startsAt=policy.starts_at if policy else None,
            endsAt=policy.ends_at if policy else None,
        )


system_maintenance_service = SystemMaintenanceService()
