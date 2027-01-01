"""Account credit score kept in an append-only ledger.

Rules: docs/ai_review_trust_design.md, section 帳號信用分數.
"""

import logging
import uuid
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.credit_adjustment_suggestion import CreditAdjustmentSuggestion
from app.models.credit_ledger_entry import CreditLedgerEntry
from app.models.user import User
from app.repositories.credit_ledger_repo import credit_ledger_repo as repo
from app.schemas.credit import CreditEntryOut, CreditEntryPage, CreditUserOut, CreditUserPage

logger = logging.getLogger(__name__)

PENALTY, ADMIN_ADJUSTMENT = "penalty", "admin_adjustment"


async def current_score(db: AsyncSession, user_id: uuid.UUID) -> int:
    latest = await repo.latest_score(db, user_id)
    return get_settings().credit_score_initial if latest is None else latest


async def _append(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    reason_code: str,
    requested: int,
    actor: uuid.UUID | None,
    note: str | None,
    suggestion_id: int | None = None,
    reverses: CreditLedgerEntry | None = None,
) -> CreditLedgerEntry:
    """Apply one change to the latest score, clamped to the score range. Takes the user's row lock."""
    if not await repo.lock_user(db, user_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User {user_id} not found")
    before = await current_score(db, user_id)
    after = max(0, min(get_settings().credit_score_max, before + requested))
    return await repo.add(
        db,
        CreditLedgerEntry(
            user_id=user_id,
            reason_code=reason_code,
            requested_delta=requested,
            applied_delta=after - before,
            score_after=after,
            suggestion_id=suggestion_id,
            reverses_entry_id=reverses.id if reverses is not None else None,
            note=note,
            created_by_user_id=actor,
        ),
    )


async def record_penalty(db: AsyncSession, suggestion: CreditAdjustmentSuggestion, *, actor: uuid.UUID) -> CreditLedgerEntry:
    """Deduct for a suggestion that was just confirmed."""
    entry = await _append(
        db,
        suggestion.user_id,
        reason_code=PENALTY,
        requested=-get_settings().credit_score_penalty,
        actor=actor,
        note=suggestion.decision_note,
        suggestion_id=suggestion.id,
    )
    logger.info("Credit penalty recorded suggestion_id=%s entry_id=%s", suggestion.id, entry.id)
    return entry


async def reverse_penalty(
    db: AsyncSession, suggestion: CreditAdjustmentSuggestion, *, actor: uuid.UUID, note: str
) -> CreditLedgerEntry | None:
    """Give back what a revoked suggestion's penalty actually deducted. No-op if it never deducted."""
    penalty = await repo.penalty_for_suggestion(db, suggestion.id)
    if penalty is None or await repo.is_reversed(db, penalty.id):
        return None
    return await _append(
        db,
        suggestion.user_id,
        reason_code=PENALTY,
        requested=-penalty.applied_delta,
        actor=actor,
        note=note,
        suggestion_id=suggestion.id,
        reverses=penalty,
    )


async def admin_adjust(db: AsyncSession, user_id: uuid.UUID, *, delta: int, reason: str, admin_id: uuid.UUID) -> CreditEntryOut:
    entry = await _append(db, user_id, reason_code=ADMIN_ADJUSTMENT, requested=delta, actor=admin_id, note=reason)
    logger.info("Credit adjusted by admin entry_id=%s requested=%s applied=%s admin_id=%s", entry.id, delta, entry.applied_delta, admin_id)
    return await _entry_view(db, entry.id)


async def admin_revoke(db: AsyncSession, entry_id: int, *, reason: str, admin_id: uuid.UUID) -> CreditEntryOut:
    entry = await repo.get(db, entry_id)
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Credit entry {entry_id} not found")
    if entry.reason_code != ADMIN_ADJUSTMENT:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Penalties are revoked from their credit suggestion")
    if entry.reverses_entry_id is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A reversal cannot be revoked")
    # Lock the user first, as every credit change does, then re-check under the lock.
    await repo.lock_user(db, entry.user_id)
    if await repo.is_reversed(db, entry.id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Adjustment is already revoked")
    reversal = await _append(
        db, entry.user_id, reason_code=ADMIN_ADJUSTMENT, requested=-entry.applied_delta, actor=admin_id, note=reason, reverses=entry
    )
    logger.info("Credit adjustment revoked entry_id=%s reversal_id=%s admin_id=%s", entry_id, reversal.id, admin_id)
    return await _entry_view(db, reversal.id)


def _entry_out(entry: CreditLedgerEntry, user_name: str, actor_name: str | None, review_id: int | None, reversed_: bool) -> CreditEntryOut:
    return CreditEntryOut.model_validate(entry).model_copy(
        update={
            "user_display_name": user_name,
            "created_by_display_name": actor_name,
            "review_id": review_id,
            "is_reversed": reversed_,
        }
    )


async def _entry_view(db: AsyncSession, entry_id: int) -> CreditEntryOut:
    rows, _ = await repo.list_entries(db, entry_id=entry_id, limit=1, offset=0)
    return _entry_out(*rows[0])


async def list_entries(db: AsyncSession, *, user_id: uuid.UUID | None, limit: int, offset: int) -> CreditEntryPage:
    rows, total = await repo.list_entries(db, user_id=user_id, limit=limit, offset=offset)
    return CreditEntryPage(items=[_entry_out(*row) for row in rows], total=total)


async def list_users(db: AsyncSession, *, q: str | None, limit: int, offset: int) -> CreditUserPage:
    rows, total = await repo.list_users(
        db, q=(q or "").strip() or None, initial=get_settings().credit_score_initial, limit=limit, offset=offset
    )
    return CreditUserPage(items=[_user_out(*row) for row in rows], total=total)


async def get_user(db: AsyncSession, user_id: uuid.UUID) -> CreditUserOut:
    rows, _ = await repo.list_users(db, user_id=user_id, initial=get_settings().credit_score_initial, limit=1, offset=0)
    if not rows:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User {user_id} not found")
    return _user_out(*rows[0])


def _user_out(user: User, score: int, last_changed_at: datetime | None, confirmed: int, suggested: int) -> CreditUserOut:
    return CreditUserOut(
        user_id=user.id,
        display_name=user.display_name,
        email=user.email,
        is_active=user.is_active,
        credit_score=score,
        confirmed_penalties=confirmed,
        suggested_penalties=suggested,
        last_changed_at=last_changed_at,
        created_at=user.created_at,
    )
