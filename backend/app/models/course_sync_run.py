from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy import CheckConstraint, DateTime, Index, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

# Terminal states are "succeeded", "failed" and "rejected"; "running" is the only
# non-terminal one. "rejected" means the guard in sync_courses_task refused the payload
# before any write — recorded so a working guard is distinguishable from a sync that
# never happened. See ADR 0002 §3.7.2.
SYNC_RUN_STATUSES = ("running", "succeeded", "failed", "rejected")


class CourseSyncRun(Base):
    __tablename__ = "course_sync_runs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    # Arq job id, so GET /api/v1/admin/sync/{job_id} can resolve a run without a second
    # identifier travelling through the scheduled action.
    job_id: Mapped[str] = mapped_column(Text, nullable=False)
    semester: Mapped[str | None] = mapped_column(Text)
    source_version: Mapped[str | None] = mapped_column(Text)
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(Text, nullable=False)
    # Rows affected per table, keyed by table name.
    affected: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default="{}")
    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint(
            "status IN ('running', 'succeeded', 'failed', 'rejected')",
            name="ck_course_sync_runs_status",
        ),
        Index("uq_course_sync_runs_job_id", "job_id", unique=True),
        Index("idx_course_sync_runs_started_at", sa.text("started_at DESC")),
    )
