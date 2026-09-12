from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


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
