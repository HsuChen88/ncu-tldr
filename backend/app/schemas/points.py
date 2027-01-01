from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

PointReasonCode = Literal["review_base", "review_specific", "first_writer", "shop_purchase"]


class PointEntryOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: int
    amount: int
    reason_code: PointReasonCode = Field(alias="reasonCode")
    review_id: int | None = Field(alias="reviewId")
    review_version: int | None = Field(alias="reviewVersion")
    course_id: int | None = Field(alias="courseId")
    course_title: str | None = Field(alias="courseTitle", default=None)
    reverses_entry_id: int | None = Field(alias="reversesEntryId")
    revoke_source: Literal["system", "admin"] | None = Field(alias="revokeSource")
    #: True for a grant that a later row reverses; always False for a reversal row.
    is_revoked: bool = Field(alias="isRevoked", default=False)
    created_at: datetime = Field(alias="createdAt")


class AdminPointEntryOut(PointEntryOut):
    user_id: UUID = Field(alias="userId")
    user_display_name: str | None = Field(alias="userDisplayName", default=None)
    note: str | None
    created_by_user_id: UUID | None = Field(alias="createdByUserId")


class AdminPointEntryPage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[AdminPointEntryOut]
    total: int


class PointRevokeIn(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)


class MyPointsOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    balance: int
    entries: list[PointEntryOut]
    total: int
