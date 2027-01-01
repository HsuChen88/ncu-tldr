from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Index, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class CourseSyncSnapshot(Base):
    """One distinct course snapshot as received from ncu-course-fetcher.

    Kept indefinitely as the source archive. Distinct by ``content_sha256``, a hash of the
    canonical ``data`` object only: ``meta.updatedAt`` changes on every fetch, so hashing it
    would store an identical copy every day. TOAST compresses ``payload`` on disk.
    """

    __tablename__ = "course_sync_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    content_sha256: Mapped[str] = mapped_column(Text, nullable=False)
    semester: Mapped[str | None] = mapped_column(Text)
    source_version: Mapped[str | None] = mapped_column(Text)
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The whole file as received, meta included.
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (Index("uq_course_sync_snapshots_content_sha256", "content_sha256", unique=True),)
