import uuid

from sqlalchemy import exists, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.course import Course
from app.models.point_ledger_entry import PointLedgerEntry
from app.models.review_moderation_job import ReviewModerationJob
from app.models.user import User

#: Namespace for ``pg_advisory_xact_lock(namespace, course_id)`` guarding first-writer grants.
_FIRST_WRITER_LOCK_NAMESPACE = 7301

_Reversal = aliased(PointLedgerEntry)


def _is_live():
    """A grant that no row reverses."""
    return PointLedgerEntry.reverses_entry_id.is_(None) & ~exists().where(_Reversal.reverses_entry_id == PointLedgerEntry.id)


class PointLedgerRepository:
    async def live_grants_for_review(self, db: AsyncSession, review_id: int) -> list[PointLedgerEntry]:
        result = await db.execute(select(PointLedgerEntry).where(PointLedgerEntry.review_id == review_id, _is_live()))
        return list(result.scalars().all())

    async def admin_revoked(self, db: AsyncSession, *, review_id: int, review_version: int, reason_code: str) -> bool:
        grant = aliased(PointLedgerEntry)
        stmt = select(
            exists().where(
                PointLedgerEntry.revoke_source == "admin",
                PointLedgerEntry.reverses_entry_id == grant.id,
                grant.review_id == review_id,
                grant.review_version == review_version,
                grant.reason_code == reason_code,
            )
        )
        return bool((await db.execute(stmt)).scalar())

    async def lock_course_first_writer(self, db: AsyncSession, course_id: int) -> None:
        await db.execute(
            text("SELECT pg_advisory_xact_lock(:ns, :course_id)"),
            {"ns": _FIRST_WRITER_LOCK_NAMESPACE, "course_id": course_id},
        )

    async def course_has_live_first_writer(self, db: AsyncSession, course_id: int) -> bool:
        stmt = select(
            exists().where(
                PointLedgerEntry.course_id == course_id,
                PointLedgerEntry.reason_code == "first_writer",
                _is_live(),
            )
        )
        return bool((await db.execute(stmt)).scalar())

    async def latest_succeeded_judgments(self, db: AsyncSession, review_id: int, review_version: int) -> dict | None:
        stmt = (
            select(ReviewModerationJob.judgments)
            .where(
                ReviewModerationJob.review_id == review_id,
                ReviewModerationJob.review_version == review_version,
                ReviewModerationJob.status == "succeeded",
            )
            .order_by(ReviewModerationJob.id.desc())
            .limit(1)
        )
        return (await db.execute(stmt)).scalar_one_or_none()

    async def add(self, db: AsyncSession, entry: PointLedgerEntry) -> PointLedgerEntry:
        db.add(entry)
        await db.flush()
        return entry

    async def get_for_update(self, db: AsyncSession, entry_id: int) -> PointLedgerEntry | None:
        result = await db.execute(select(PointLedgerEntry).where(PointLedgerEntry.id == entry_id).with_for_update())
        return result.scalar_one_or_none()

    async def is_reversed(self, db: AsyncSession, entry_id: int) -> bool:
        stmt = select(exists().where(PointLedgerEntry.reverses_entry_id == entry_id))
        return bool((await db.execute(stmt)).scalar())

    async def balance(self, db: AsyncSession, user_id: uuid.UUID) -> int:
        stmt = select(func.coalesce(func.sum(PointLedgerEntry.amount), 0)).where(PointLedgerEntry.user_id == user_id)
        return int((await db.execute(stmt)).scalar_one())

    async def list_entries(
        self,
        db: AsyncSession,
        *,
        user_id: uuid.UUID | None = None,
        review_id: int | None = None,
        limit: int,
        offset: int,
    ) -> tuple[list[tuple[PointLedgerEntry, str | None, str | None, bool]], int]:
        """Entries newest first, with the user's display name, the course title and whether a grant is reversed."""
        conditions = []
        if user_id is not None:
            conditions.append(PointLedgerEntry.user_id == user_id)
        if review_id is not None:
            conditions.append(PointLedgerEntry.review_id == review_id)
        reversed_flag = exists().where(_Reversal.reverses_entry_id == PointLedgerEntry.id).label("is_reversed")
        stmt = (
            select(PointLedgerEntry, User.display_name, Course.title, reversed_flag)
            .join(User, User.id == PointLedgerEntry.user_id)
            .outerjoin(Course, Course.id == PointLedgerEntry.course_id)
            .where(*conditions)
            .order_by(PointLedgerEntry.created_at.desc(), PointLedgerEntry.id.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = [(e, name, title, bool(flag)) for e, name, title, flag in (await db.execute(stmt)).all()]
        total = (await db.execute(select(func.count()).select_from(PointLedgerEntry).where(*conditions))).scalar_one()
        return rows, int(total)


point_ledger_repo = PointLedgerRepository()
