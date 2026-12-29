"""Review points (rewards) and the derived account credit score (penalties).

Rules: docs/ai_review_trust_design.md, section 評論積分與帳號信用分數.
"""

import logging
import uuid
from dataclasses import dataclass, field

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.point_ledger_entry import PointLedgerEntry
from app.models.review import Review
from app.repositories.point_ledger_repo import point_ledger_repo as repo
from app.schemas.points import AdminPointEntryOut, AdminPointEntryPage, MyPointsOut, PointEntryOut

logger = logging.getLogger(__name__)

BASE, SPECIFIC, FIRST_WRITER = "review_base", "review_specific", "first_writer"


@dataclass
class ReconcileResult:
    granted: list[str] = field(default_factory=list)
    revoked: list[str] = field(default_factory=list)


def _amounts() -> dict[str, int]:
    s = get_settings()
    return {BASE: s.review_points_base, SPECIFIC: s.review_points_specific, FIRST_WRITER: s.review_points_first_writer}


def _has_text(review: Review) -> bool:
    return bool((review.content or "").strip())


def _is_specific(judgments: dict | None) -> bool:
    """Jev confidently found course-related information (question 2)."""
    item = (judgments or {}).get("course_related_info") or {}
    threshold = get_settings().review_moderation_confidence_threshold
    return item.get("answer") == "yes" and float(item.get("confidence") or 0) >= threshold


async def _earned(db: AsyncSession, review: Review) -> set[str]:
    """Items the review's current state earns, before the first-writer availability check."""
    if review.is_deleted or review.user_id is None:
        return set()
    if review.moderation_status == "not_required":
        return {BASE}
    if review.moderation_status != "accepted" or review.moderated_version != review.version:
        return set()
    earned = {BASE}
    if _has_text(review):
        earned.add(FIRST_WRITER)
        if _is_specific(await repo.latest_succeeded_judgments(db, review.id, review.version)):
            earned.add(SPECIFIC)
    return earned


def _reversal(grant: PointLedgerEntry, *, source: str, note: str | None = None, actor: uuid.UUID | None = None) -> PointLedgerEntry:
    return PointLedgerEntry(
        user_id=grant.user_id,
        amount=-grant.amount,
        reason_code=grant.reason_code,
        review_id=grant.review_id,
        review_version=grant.review_version,
        course_id=grant.course_id,
        reverses_entry_id=grant.id,
        revoke_source=source,
        note=note,
        created_by_user_id=actor,
    )


async def _lock_review(db: AsyncSession, review_id: int) -> None:
    # Lock only; do not refresh the caller's (already flushed) object.
    await db.execute(select(Review.id).where(Review.id == review_id).with_for_update())


async def reconcile_review_points(db: AsyncSession, review: Review) -> ReconcileResult:
    """Make the review's live grants match what its current state earns.

    Runs inside the caller's transaction after the review change is applied; does not commit.
    Idempotent: a second call with the same state writes nothing.
    """
    await db.flush()
    await _lock_review(db, review.id)
    result = ReconcileResult()
    earned = await _earned(db, review)

    kept: set[str] = set()
    for grant in await repo.live_grants_for_review(db, review.id):
        if grant.reason_code in earned and grant.review_version == review.version and grant.reason_code not in kept:
            kept.add(grant.reason_code)
            continue
        await repo.add(db, _reversal(grant, source="system"))
        result.revoked.append(grant.reason_code)

    amounts = _amounts()
    for code in sorted(earned - kept):
        if amounts[code] <= 0:
            continue
        if await repo.admin_revoked(db, review_id=review.id, review_version=review.version, reason_code=code):
            continue
        if code == FIRST_WRITER:
            await repo.lock_course_first_writer(db, review.course_id)
            if await repo.course_has_live_first_writer(db, review.course_id):
                continue
        await repo.add(
            db,
            PointLedgerEntry(
                user_id=review.user_id,
                amount=amounts[code],
                reason_code=code,
                review_id=review.id,
                review_version=review.version,
                course_id=review.course_id,
            ),
        )
        result.granted.append(code)

    if result.granted or result.revoked:
        logger.info(
            "Review points reconciled review_id=%s version=%s granted=%s revoked=%s",
            review.id,
            review.version,
            result.granted,
            result.revoked,
        )
    return result


async def admin_revoke_entry(db: AsyncSession, entry_id: int, *, admin_id: uuid.UUID, reason: str) -> PointLedgerEntry:
    """Reverse one live grant. Blocks automatic re-granting of that item for the same review version."""
    entry = await db.get(PointLedgerEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Ledger entry {entry_id} not found")
    # Same lock order as reconcile: review row first, then the grant.
    if entry.review_id is not None:
        await _lock_review(db, entry.review_id)
    entry = await repo.get_for_update(db, entry_id)
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Ledger entry {entry_id} not found")
    if entry.reverses_entry_id is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only a grant can be revoked")
    if await repo.is_reversed(db, entry_id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Grant is already revoked")
    reversal = await repo.add(db, _reversal(entry, source="admin", note=reason, actor=admin_id))
    logger.info("Points grant revoked by admin entry_id=%s reversal_id=%s admin_id=%s", entry_id, reversal.id, admin_id)
    return reversal


def credit_score(confirmed_penalties: int) -> int:
    s = get_settings()
    return max(0, s.credit_score_initial - s.credit_score_penalty * confirmed_penalties)


async def list_admin_entries(
    db: AsyncSession, *, user_id: uuid.UUID | None, review_id: int | None, limit: int, offset: int
) -> AdminPointEntryPage:
    rows, total = await repo.list_entries(db, user_id=user_id, review_id=review_id, limit=limit, offset=offset)
    items = [
        AdminPointEntryOut.model_validate(entry).model_copy(
            update={"user_display_name": name, "course_title": title, "is_revoked": reversed_}
        )
        for entry, name, title, reversed_ in rows
    ]
    return AdminPointEntryPage(items=items, total=total)


async def my_points(db: AsyncSession, user_id: uuid.UUID, *, limit: int, offset: int) -> MyPointsOut:
    rows, total = await repo.list_entries(db, user_id=user_id, limit=limit, offset=offset)
    entries = [
        PointEntryOut.model_validate(entry).model_copy(update={"course_title": title, "is_revoked": reversed_})
        for entry, _, title, reversed_ in rows
    ]
    return MyPointsOut(balance=await repo.balance(db, user_id), entries=entries, total=total)
