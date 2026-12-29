import uuid
from datetime import datetime

from sqlalchemy import exists, func, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.credit_adjustment_suggestion import CreditAdjustmentSuggestion
from app.models.credit_ledger_entry import CreditLedgerEntry
from app.models.user import User

_Reversal = aliased(CreditLedgerEntry)
_Actor = aliased(User)


def _like(q: str) -> str:
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class CreditLedgerRepository:
    async def lock_user(self, db: AsyncSession, user_id: uuid.UUID) -> bool:
        """Serialize one user's credit changes so each one applies to the latest score."""
        result = await db.execute(select(User.id).where(User.id == user_id).with_for_update())
        return result.scalar_one_or_none() is not None

    async def latest_score(self, db: AsyncSession, user_id: uuid.UUID) -> int | None:
        stmt = (
            select(CreditLedgerEntry.score_after).where(CreditLedgerEntry.user_id == user_id).order_by(CreditLedgerEntry.id.desc()).limit(1)
        )
        return (await db.execute(stmt)).scalar_one_or_none()

    async def add(self, db: AsyncSession, entry: CreditLedgerEntry) -> CreditLedgerEntry:
        db.add(entry)
        await db.flush()
        return entry

    async def get(self, db: AsyncSession, entry_id: int) -> CreditLedgerEntry | None:
        result = await db.execute(select(CreditLedgerEntry).where(CreditLedgerEntry.id == entry_id))
        return result.scalar_one_or_none()

    async def is_reversed(self, db: AsyncSession, entry_id: int) -> bool:
        stmt = select(exists().where(CreditLedgerEntry.reverses_entry_id == entry_id))
        return bool((await db.execute(stmt)).scalar_one())

    async def penalty_for_suggestion(self, db: AsyncSession, suggestion_id: int) -> CreditLedgerEntry | None:
        stmt = select(CreditLedgerEntry).where(
            CreditLedgerEntry.suggestion_id == suggestion_id, CreditLedgerEntry.reverses_entry_id.is_(None)
        )
        return (await db.execute(stmt)).scalar_one_or_none()

    async def list_entries(
        self,
        db: AsyncSession,
        *,
        user_id: uuid.UUID | None = None,
        entry_id: int | None = None,
        limit: int,
        offset: int,
    ) -> tuple[list[tuple[CreditLedgerEntry, str, str | None, int | None, bool]], int]:
        """Entries newest first, with the user's and actor's display names, the suggestion's review and a reversed flag."""
        conditions = []
        if user_id is not None:
            conditions.append(CreditLedgerEntry.user_id == user_id)
        if entry_id is not None:
            conditions.append(CreditLedgerEntry.id == entry_id)
        reversed_flag = exists().where(_Reversal.reverses_entry_id == CreditLedgerEntry.id).label("is_reversed")
        stmt = (
            select(CreditLedgerEntry, User.display_name, _Actor.display_name, CreditAdjustmentSuggestion.review_id, reversed_flag)
            .join(User, User.id == CreditLedgerEntry.user_id)
            .outerjoin(_Actor, _Actor.id == CreditLedgerEntry.created_by_user_id)
            .outerjoin(CreditAdjustmentSuggestion, CreditAdjustmentSuggestion.id == CreditLedgerEntry.suggestion_id)
            .where(*conditions)
            .order_by(CreditLedgerEntry.id.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = [(e, name, actor, review_id, bool(flag)) for e, name, actor, review_id, flag in (await db.execute(stmt)).all()]
        total = (await db.execute(select(func.count()).select_from(CreditLedgerEntry).where(*conditions))).scalar_one()
        return rows, int(total)

    async def list_users(
        self,
        db: AsyncSession,
        *,
        q: str | None = None,
        user_id: uuid.UUID | None = None,
        initial: int,
        limit: int,
        offset: int,
    ) -> tuple[list[tuple[User, int, datetime | None, int, int]], int]:
        """Users with their score, last change and live penalty counts, lowest score first."""
        latest = (
            select(CreditLedgerEntry.score_after, CreditLedgerEntry.created_at)
            .where(CreditLedgerEntry.user_id == User.id)
            .order_by(CreditLedgerEntry.id.desc())
            .limit(1)
            .lateral()
        )

        def _count(status: str):
            return (
                select(func.count(CreditAdjustmentSuggestion.id))
                .where(CreditAdjustmentSuggestion.user_id == User.id, CreditAdjustmentSuggestion.status == status)
                .scalar_subquery()
            )

        score = func.coalesce(latest.c.score_after, initial)
        conditions = []
        if user_id is not None:
            conditions.append(User.id == user_id)
        if q:
            pattern = _like(q)
            conditions.append(or_(User.display_name.ilike(pattern, escape="\\"), User.email.ilike(pattern, escape="\\")))
        stmt = (
            select(User, score.label("score"), latest.c.created_at, _count("confirmed"), _count("suggested"))
            .outerjoin(latest, true())
            .where(*conditions)
            .order_by(score, User.display_name, User.id)
            .limit(limit)
            .offset(offset)
        )
        rows = [(u, int(s), at, int(c), int(p)) for u, s, at, c, p in (await db.execute(stmt)).all()]
        total = (await db.execute(select(func.count()).select_from(User).where(*conditions))).scalar_one()
        return rows, int(total)


credit_ledger_repo = CreditLedgerRepository()
