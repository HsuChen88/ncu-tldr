from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

MaintenanceMode = Literal["off", "manual", "scheduled"]


class MaintenanceUpdate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    mode: MaintenanceMode
    starts_at: datetime | None = Field(alias="startsAt", default=None)
    ends_at: datetime | None = Field(alias="endsAt", default=None)

    @model_validator(mode="after")
    def validate_schedule(self):
        if self.mode == "scheduled":
            if self.starts_at is None or self.ends_at is None:
                raise ValueError("Scheduled maintenance requires a start and end time")
            if self.starts_at.tzinfo is None or self.ends_at.tzinfo is None:
                raise ValueError("Maintenance times must include a timezone")
            if self.starts_at >= self.ends_at:
                raise ValueError("Maintenance end must be after start")
        elif self.starts_at is not None or self.ends_at is not None:
            raise ValueError("Only scheduled maintenance accepts start and end times")
        return self


class MaintenanceStatus(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    mode: MaintenanceMode
    active: bool
    starts_at: datetime | None = Field(alias="startsAt")
    ends_at: datetime | None = Field(alias="endsAt")


class MaintenanceSettings(MaintenanceStatus):
    updated_at: datetime | None = Field(alias="updatedAt")
    updated_by: UUID | None = Field(alias="updatedBy")
