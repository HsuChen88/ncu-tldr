"""add users.is_admin

Revision ID: e3a7c9b15d24
Revises: d7e8f9a0b1c2
Create Date: 2026-09-12

Note:
    /admin-console 需要一個可稽核的管理者旗標，不能只靠共用金鑰。
    這裡沿用 v21 的做法直接讀 os.environ 的 ADMIN_EMAIL：migration 在 CI 空庫
    情境下也要能跑，未設定時安靜跳過提升，不視為錯誤。
    任何文件或 log 都不得記錄實際憑證值，見 AGENTS.md。
"""

import logging
import os
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e3a7c9b15d24"
down_revision: Union[str, Sequence[str], None] = "d7e8f9a0b1c2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_ADMIN_EMAIL_ENV = "ADMIN_EMAIL"

logger = logging.getLogger("alembic.runtime.migration")


def upgrade() -> None:
    """Add the admin flag and promote the seeded management account."""
    op.add_column(
        "users",
        sa.Column("is_admin", sa.Boolean(), server_default="false", nullable=False),
    )

    email = os.environ.get(_ADMIN_EMAIL_ENV, "").strip().lower()
    if not email:
        logger.info("%s not set; no user promoted to admin.", _ADMIN_EMAIL_ENV)
        return

    bind = op.get_bind()
    result = bind.execute(
        sa.text("UPDATE users SET is_admin = true WHERE lower(email) = :email"),
        {"email": email},
    )
    logger.info("Promoted %s user(s) to admin from %s.", result.rowcount, _ADMIN_EMAIL_ENV)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("users", "is_admin")
