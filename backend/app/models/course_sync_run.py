from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

# "running" is the only non-terminal state. "unchanged" is a success that wrote nothing:
# the snapshot matched the one last applied. "rejected" means the stale-snapshot guard
# refused the payload before any write — recorded so a working guard is distinguishable
# from a sync that never happened. See ADR 0002 §3.7.2 and ADR 0003.
SYNC_RUN_STATUSES = ("running", "succeeded", "unchanged", "failed", "rejected")
SYNC_RUN_SUCCESS_STATUSES = ("succeeded", "unchanged")
SYNC_RUN_STAGES = ("fetch", "import")
SYNC_RUN_TRIGGERS = ("scheduled", "manual")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class CourseSyncRun(Base):
    __tablename__ = "course_sync_runs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    # Only runs from the retired HTTP/arq path carry one.
    job_id: Mapped[str | None] = mapped_column(Text)
    # Null when the run failed before a snapshot existed (fetch stage, unreadable file).
    snapshot_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("course_sync_snapshots.id", ondelete="RESTRICT"))
    stage: Mapped[str] = mapped_column(Text, nullable=False, server_default="import")
    trigger: Mapped[str] = mapped_column(Text, nullable=False, server_default="manual")
    semester: Mapped[str | None] = mapped_column(Text)
    source_version: Mapped[str | None] = mapped_column(Text)
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(Text, nullable=False)
    # Rows affected per table, keyed by table name.
    affected: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default="{}")
    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # When the failure alert went out; null for successes and for alerts that failed to send.
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint(_in("status", SYNC_RUN_STATUSES), name="ck_course_sync_runs_status"),
        CheckConstraint(_in("stage", SYNC_RUN_STAGES), name="ck_course_sync_runs_stage"),
        CheckConstraint(_in("trigger", SYNC_RUN_TRIGGERS), name="ck_course_sync_runs_trigger"),
        Index("uq_course_sync_runs_job_id", "job_id", unique=True),
        Index("idx_course_sync_runs_started_at", sa.text("started_at DESC")),
        Index("idx_course_sync_runs_snapshot_id", "snapshot_id"),
    )
