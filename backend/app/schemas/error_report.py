from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

ErrorReportSource = Literal["user", "server"]
ErrorReportStatus = Literal["new", "investigating", "resolved", "ignored"]


class ErrorReportCreate(BaseModel):
    """Payload sent by the in-app「傳送錯誤資訊」dialog.

    Every field is bounded so a runaway client loop cannot fill the table with
    megabyte-sized stacks.
    """

    model_config = ConfigDict(populate_by_name=True)

    message: str = Field(min_length=1, max_length=2000)
    error_id: str | None = Field(alias="errorId", default=None, max_length=36)
    stack: str | None = Field(default=None, max_length=8000)
    user_description: str | None = Field(alias="userDescription", default=None, max_length=1000)
    route: str | None = Field(default=None, max_length=500)
    api_path: str | None = Field(alias="apiPath", default=None, max_length=500)
    http_status: int | None = Field(alias="httpStatus", default=None, ge=0, le=599)
    app_version: str | None = Field(alias="appVersion", default=None, max_length=32)


class ErrorReportCreated(BaseModel):
    """Acknowledgement returned to the reporter."""

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: UUID
    error_id: str = Field(alias="errorId")


class ErrorReportUpdate(BaseModel):
    """Triage update from /admin-console."""

    model_config = ConfigDict(populate_by_name=True)

    status: ErrorReportStatus | None = None
    admin_note: str | None = Field(alias="adminNote", default=None, max_length=2000)


class ErrorReportOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: UUID
    error_id: str = Field(alias="errorId")
    source: ErrorReportSource
    status: ErrorReportStatus
    user_id: UUID | None = Field(alias="userId")
    message: str
    stack: str | None
    user_description: str | None = Field(alias="userDescription")
    route: str | None
    api_path: str | None = Field(alias="apiPath")
    http_status: int | None = Field(alias="httpStatus")
    user_agent: str | None = Field(alias="userAgent")
    app_version: str | None = Field(alias="appVersion")
    admin_note: str | None = Field(alias="adminNote")
    created_at: datetime = Field(alias="createdAt")
    resolved_at: datetime | None = Field(alias="resolvedAt")


class ErrorReportPage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[ErrorReportOut]
    total: int
