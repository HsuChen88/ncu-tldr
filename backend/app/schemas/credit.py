from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

CreditReasonCode = Literal["penalty", "admin_adjustment"]


class CreditEntryOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: int
    user_id: UUID = Field(alias="userId")
    user_display_name: str | None = Field(alias="userDisplayName", default=None)
    reason_code: CreditReasonCode = Field(alias="reasonCode")
    requested_delta: int = Field(alias="requestedDelta")
    applied_delta: int = Field(alias="appliedDelta")
    score_after: int = Field(alias="scoreAfter")
    suggestion_id: int | None = Field(alias="suggestionId")
    review_id: int | None = Field(alias="reviewId", default=None)
    reverses_entry_id: int | None = Field(alias="reversesEntryId")
    #: True for an entry that a later row reverses; always False for a reversal row.
    is_reversed: bool = Field(alias="isReversed", default=False)
    note: str | None
    created_by_user_id: UUID | None = Field(alias="createdByUserId")
    created_by_display_name: str | None = Field(alias="createdByDisplayName", default=None)
    created_at: datetime = Field(alias="createdAt")


class CreditEntryPage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[CreditEntryOut]
    total: int


class CreditUserOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    user_id: UUID = Field(alias="userId")
    display_name: str = Field(alias="displayName")
    email: str
    is_active: bool = Field(alias="isActive")
    credit_score: int = Field(alias="creditScore")
    confirmed_penalties: int = Field(alias="confirmedPenalties")
    suggested_penalties: int = Field(alias="suggestedPenalties")
    last_changed_at: datetime | None = Field(alias="lastChangedAt")
    created_at: datetime = Field(alias="createdAt")


class CreditUserPage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[CreditUserOut]
    total: int


class CreditAdjustIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    delta: int = Field(ge=-100, le=100)
    reason: str = Field(min_length=1, max_length=2000)

    @field_validator("delta")
    @classmethod
    def _nonzero(cls, value: int) -> int:
        if value == 0:
            raise ValueError("delta must not be 0")
        return value

    @field_validator("reason")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("reason must not be blank")
        return value.strip()


class CreditEntryRevokeIn(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)

    @field_validator("reason")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("reason must not be blank")
        return value.strip()
