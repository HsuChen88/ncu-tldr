from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CourseSyncRunOut(BaseModel):
    """One course sync attempt, as listed on the admin console."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    status: str
    stage: str
    trigger: str
    semester: str | None = None
    source_version: str | None = Field(alias="sourceVersion", default=None)
    source_updated_at: datetime | None = Field(alias="sourceUpdatedAt", default=None)
    snapshot_id: int | None = Field(alias="snapshotId", default=None)
    affected: dict[str, int] = Field(default_factory=dict)
    error_message: str | None = Field(alias="errorMessage", default=None)
    started_at: datetime = Field(alias="startedAt")
    finished_at: datetime | None = Field(alias="finishedAt", default=None)
    notified_at: datetime | None = Field(alias="notifiedAt", default=None)


class CourseSyncHealth(BaseModel):
    """Whether course data is as fresh as the schedule promises.

    ``overdue`` catches what an alert mail cannot: a timer that never fired sends nothing.
    """

    model_config = ConfigDict(populate_by_name=True)

    last_success_at: datetime | None = Field(alias="lastSuccessAt", default=None)
    in_season: bool = Field(alias="inSeason")
    overdue: bool
    overdue_after_hours: int = Field(alias="overdueAfterHours")
    season_months: list[int] = Field(alias="seasonMonths")


class CourseSyncRunPage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[CourseSyncRunOut]
    total: int
    health: CourseSyncHealth


class SyncRunOut(BaseModel):
    """Outcome of one course sync.

    ``status`` is "queued" when no run row exists yet — the job is enqueued but the worker
    has not claimed it. The terminal states come from the row: succeeded, failed, or
    rejected (the payload was refused before any write).
    """

    job_id: str = Field(alias="jobId")
    status: str
    semester: str | None = None
    source_version: str | None = Field(alias="sourceVersion", default=None)
    source_updated_at: datetime | None = Field(alias="sourceUpdatedAt", default=None)
    affected: dict[str, int] = Field(default_factory=dict)
    error_message: str | None = Field(alias="errorMessage", default=None)
    started_at: datetime | None = Field(alias="startedAt", default=None)
    finished_at: datetime | None = Field(alias="finishedAt", default=None)

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
