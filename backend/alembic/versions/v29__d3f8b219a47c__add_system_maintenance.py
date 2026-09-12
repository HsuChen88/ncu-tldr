"""Add the singleton system-maintenance policy."""

import sqlalchemy as sa

from alembic import op

revision = "d3f8b219a47c"
down_revision = "f4b7a2d53c10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "system_maintenance",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("mode", sa.String(16), nullable=False, server_default="off"),
        sa.Column("starts_at", sa.DateTime(timezone=True)),
        sa.Column("ends_at", sa.DateTime(timezone=True)),
        sa.Column("updated_by", sa.UUID(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("id = 1", name="ck_system_maintenance_singleton"),
        sa.CheckConstraint("mode IN ('off', 'manual', 'scheduled')", name="ck_system_maintenance_mode"),
        sa.CheckConstraint(
            "(mode = 'scheduled' AND starts_at IS NOT NULL AND ends_at IS NOT NULL AND starts_at < ends_at) "
            "OR (mode <> 'scheduled' AND starts_at IS NULL AND ends_at IS NULL)",
            name="ck_system_maintenance_schedule",
        ),
    )
    op.execute("INSERT INTO system_maintenance (id, mode) VALUES (1, 'off')")


def downgrade() -> None:
    op.drop_table("system_maintenance")
