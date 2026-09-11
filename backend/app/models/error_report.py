import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

#: Who produced the row. ``user`` comes from the in-app "傳送錯誤資訊" dialog,
#: ``server`` is written automatically by the unhandled-exception handler.
ERROR_REPORT_SOURCES = ("user", "server")

#: Triage state shown in /admin-console.
ERROR_REPORT_STATUSES = ("new", "investigating", "resolved", "ignored")


class ErrorReport(Base):
    """One reported failure — either a user report or an automatic server 500 record.

    ``error_id`` is the correlation id: a backend 500 generates it, returns it to the
    browser, and a user report raised from that same failure carries it back, so both
    rows group together in the admin console.
    """

    __tablename__ = "error_reports"

    id: Mapped[uuid.UUID] = mapped_column(
        sa.UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=sa.text("gen_random_uuid()"),
    )
    error_id: Mapped[str] = mapped_column(String(36), nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), server_default="new", nullable=False)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)
    stack: Mapped[str | None] = mapped_column(Text, nullable=True)
    user_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    route: Mapped[str | None] = mapped_column(Text, nullable=True)
    api_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
    app_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    admin_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "source IN ('user', 'server')",
            name="ck_error_reports_source",
        ),
        CheckConstraint(
            "status IN ('new', 'investigating', 'resolved', 'ignored')",
            name="ck_error_reports_status",
        ),
        Index("idx_error_reports_created_at", sa.text("created_at DESC")),
        Index("idx_error_reports_status", "status"),
        Index("idx_error_reports_error_id", "error_id"),
    )
