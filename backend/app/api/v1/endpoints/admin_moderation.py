import logging
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.deps.auth import get_current_admin
from app.models.user import User
from app.schemas.review_moderation import (
    CreditDecisionIn,
    CreditRevokeIn,
    CreditSuggestionOut,
    CreditSuggestionPage,
    CreditSuggestionStatus,
    ModerationDecisionIn,
    ModerationListStatus,
    ModerationStatsOut,
    ReviewHistoryOut,
    ReviewModerationItem,
    ReviewModerationPage,
    UserCreditOut,
)
from app.services.review_moderation_admin_service import review_moderation_admin_service as service

router = APIRouter(tags=["admin"])
logger = logging.getLogger(__name__)


@router.get("/review-moderation", response_model=ReviewModerationPage, response_model_by_alias=True)
async def list_review_moderation(
    status: ModerationListStatus = Query(default="needs_review"),
    course_id: int | None = Query(default=None, alias="courseId"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    logger.debug("List review moderation admin_id=%s status=%s", admin.id, status)
    return await service.list_reviews(db, review_status=status, course_id=course_id, limit=limit, offset=offset)


@router.get("/review-moderation/stats", response_model=ModerationStatsOut, response_model_by_alias=True)
async def review_moderation_stats(
    days: int = Query(default=14, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return await service.stats(db, days=days)


@router.get("/review-moderation/{review_id}/history", response_model=ReviewHistoryOut, response_model_by_alias=True)
async def review_moderation_history(
    review_id: int,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return await service.review_history(db, review_id)


@router.post("/review-moderation/{review_id}/decision", response_model=ReviewModerationItem, response_model_by_alias=True)
async def decide_review_moderation(
    review_id: int,
    payload: ModerationDecisionIn,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return await service.decide(
        db,
        review_id=review_id,
        admin_id=admin.id,
        new_status=payload.status,
        review_version=payload.review_version,
        note=payload.note,
    )


@router.get("/credit-suggestions", response_model=CreditSuggestionPage, response_model_by_alias=True)
async def list_credit_suggestions(
    status: CreditSuggestionStatus = Query(default="suggested"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return await service.list_suggestions(db, suggestion_status=status, limit=limit, offset=offset)


@router.post("/credit-suggestions/{suggestion_id}/confirm", response_model=CreditSuggestionOut, response_model_by_alias=True)
async def confirm_credit_suggestion(
    suggestion_id: int,
    payload: CreditDecisionIn | None = None,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return await service.decide_suggestion(db, suggestion_id, admin_id=admin.id, confirm=True, note=payload.note if payload else None)


@router.post("/credit-suggestions/{suggestion_id}/reject", response_model=CreditSuggestionOut, response_model_by_alias=True)
async def reject_credit_suggestion(
    suggestion_id: int,
    payload: CreditDecisionIn | None = None,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return await service.decide_suggestion(db, suggestion_id, admin_id=admin.id, confirm=False, note=payload.note if payload else None)


@router.post("/credit-suggestions/{suggestion_id}/revoke", response_model=CreditSuggestionOut, response_model_by_alias=True)
async def revoke_credit_suggestion(
    suggestion_id: int,
    payload: CreditRevokeIn,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return await service.revoke_suggestion(db, suggestion_id, admin_id=admin.id, reason=payload.reason)


@router.get("/users/{user_id}/credit", response_model=UserCreditOut, response_model_by_alias=True)
async def get_user_credit(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return await service.user_credit(db, user_id)
