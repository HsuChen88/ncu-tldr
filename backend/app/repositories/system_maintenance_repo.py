from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.system_maintenance import SystemMaintenance


class SystemMaintenanceRepository:
    async def get(self, db: AsyncSession) -> SystemMaintenance | None:
        return await db.get(SystemMaintenance, 1)

    async def get_for_update(self, db: AsyncSession) -> SystemMaintenance:
        result = await db.execute(select(SystemMaintenance).where(SystemMaintenance.id == 1).with_for_update())
        policy = result.scalar_one_or_none()
        if policy is None:
            policy = SystemMaintenance(id=1, mode="off")
            db.add(policy)
            await db.flush()
        return policy


system_maintenance_repo = SystemMaintenanceRepository()
