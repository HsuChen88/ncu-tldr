import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SystemMaintenance(Base):
    """The single maintenance policy; effective state is derived from the current time."""

    __tablename__ = "system_maintenance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mode: Mapped[str] = mapped_column(String(16), nullable=False, server_default="off")
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        CheckConstraint("id = 1", name="ck_system_maintenance_singleton"),
        CheckConstraint("mode IN ('off', 'manual', 'scheduled')", name="ck_system_maintenance_mode"),
        CheckConstraint(
            "(mode = 'scheduled' AND starts_at IS NOT NULL AND ends_at IS NOT NULL AND starts_at < ends_at) "
            "OR (mode <> 'scheduled' AND starts_at IS NULL AND ends_at IS NULL)",
            name="ck_system_maintenance_schedule",
        ),
    )
