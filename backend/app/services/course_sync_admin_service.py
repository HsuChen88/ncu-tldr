"""Read side of course sync for the admin console."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.repositories.course_sync_run_repo import course_sync_run_repo
from app.schemas.course_sync import CourseSyncHealth, CourseSyncRunOut, CourseSyncRunPage

# The host timer and the course-selection calendar both run on campus time.
_CAMPUS_TZ = ZoneInfo("Asia/Taipei")


def season_months(settings: Settings) -> list[int]:
    return sorted({int(m) for m in settings.course_sync_months.split(",") if m.strip()})


def sync_health(last_success_at: datetime | None, *, now: datetime, settings: Settings) -> CourseSyncHealth:
    months = season_months(settings)
    in_season = now.astimezone(_CAMPUS_TZ).month in months
    stale = last_success_at is None or now - last_success_at > timedelta(hours=settings.course_sync_overdue_hours)
    return CourseSyncHealth(
        last_success_at=last_success_at,
        in_season=in_season,
        overdue=in_season and stale,
        overdue_after_hours=settings.course_sync_overdue_hours,
        season_months=months,
    )


class CourseSyncAdminService:
    async def list_runs(self, db: AsyncSession, *, limit: int, offset: int, now: datetime | None = None) -> CourseSyncRunPage:
        settings = get_settings()
        runs, total = await course_sync_run_repo.list_recent(db, limit=limit, offset=offset)
        last_success_at = await course_sync_run_repo.last_success_at(db)
        return CourseSyncRunPage(
            items=[CourseSyncRunOut.model_validate(run) for run in runs],
            total=total,
            health=sync_health(last_success_at, now=now or datetime.now(UTC), settings=settings),
        )


course_sync_admin_service = CourseSyncAdminService()
