from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

ModerationListStatus = Literal["pending", "accepted", "collapsed", "needs_review", "not_required"]
ManualDecisionStatus = Literal["accepted", "collapsed"]
CreditSuggestionStatus = Literal["suggested", "confirmed", "rejected", "revoked"]


class _AdminModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)


class ModerationJobOut(_AdminModel):
    id: int
    review_version: int = Field(alias="reviewVersion")
    status: str
    attempts: int
    outcome: str | None
    reasons: list[str] | None
    judgments: dict[str, Any] | None
    error_code: str | None = Field(alias="errorCode")
    model_version: str | None = Field(alias="modelVersion")
    question_set_version: str | None = Field(alias="questionSetVersion")
    rule_version: str | None = Field(alias="ruleVersion")
    finished_at: datetime | None = Field(alias="finishedAt")
    created_at: datetime = Field(alias="createdAt")
    started_at: datetime | None = Field(alias="startedAt")
    duration_ms: int | None = Field(alias="durationMs")
    prompt_tokens: int | None = Field(alias="promptTokens")
    completion_tokens: int | None = Field(alias="completionTokens")
    estimated_cost_usd: float | None = Field(alias="estimatedCostUsd")


class ReviewModerationItem(_AdminModel):
    review_id: int = Field(alias="reviewId")
    course_id: int = Field(alias="courseId")
    user_id: UUID | None = Field(alias="userId")
    version: int
    status: str
    reasons: list[str] | None
    moderated_version: int | None = Field(alias="moderatedVersion")
    moderated_at: datetime | None = Field(alias="moderatedAt")
    semester: str
    content: str | None
    course_title: str = Field(alias="courseTitle")
    user_display_name: str | None = Field(alias="userDisplayName")
    created_at: datetime = Field(alias="createdAt")
    updated_at: datetime = Field(alias="updatedAt")
    latest_job: ModerationJobOut | None = Field(alias="latestJob", default=None)
    #: Only populated by a manual ``accepted`` decision: penalties withdrawn as a side effect.
    revoked_suggestion_ids: list[int] = Field(alias="revokedSuggestionIds", default_factory=list)
    rejected_suggestion_ids: list[int] = Field(alias="rejectedSuggestionIds", default_factory=list)


class ReviewModerationPage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[ReviewModerationItem]
    total: int


class ModerationDecisionIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    status: ManualDecisionStatus
    review_version: int = Field(alias="reviewVersion")
    note: str | None = Field(default=None, max_length=2000)


class CreditSuggestionOut(_AdminModel):
    id: int
    user_id: UUID = Field(alias="userId")
    review_id: int = Field(alias="reviewId")
    review_version: int = Field(alias="reviewVersion")
    reason_codes: list[str] = Field(alias="reasonCodes")
    status: CreditSuggestionStatus
    decided_by_user_id: UUID | None = Field(alias="decidedByUserId")
    decided_at: datetime | None = Field(alias="decidedAt")
    decision_note: str | None = Field(alias="decisionNote")
    revoked_by_user_id: UUID | None = Field(alias="revokedByUserId")
    revoked_at: datetime | None = Field(alias="revokedAt")
    revoke_reason: str | None = Field(alias="revokeReason")
    created_at: datetime = Field(alias="createdAt")
    user_display_name: str | None = Field(alias="userDisplayName")
    course_id: int = Field(alias="courseId")
    course_title: str = Field(alias="courseTitle")
    review_content: str | None = Field(alias="reviewContent")


class CreditSuggestionPage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[CreditSuggestionOut]
    total: int


class CreditDecisionIn(BaseModel):
    note: str | None = Field(default=None, max_length=2000)


class CreditRevokeIn(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)


class UserCreditOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    confirmed_penalties: int = Field(alias="confirmedPenalties")
    suggested_penalties: int = Field(alias="suggestedPenalties")
