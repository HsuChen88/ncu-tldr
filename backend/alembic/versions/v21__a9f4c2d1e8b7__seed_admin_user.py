"""seed admin user

Revision ID: a9f4c2d1e8b7
Revises: f1a2b3c4d5e6
Create Date: 2026-08-24

Note:
    管理者帳密改由環境變數 ADMIN_EMAIL / ADMIN_PASSWORD 提供。
    這裡刻意直接讀 os.environ 而不走 app.config.Settings，原因是本 migration
    在 CI 空庫 / 純建表情境下也要能跑，不應因為缺少 Settings 的必填欄位而失敗；
    未設定時「安靜跳過」並輸出訊息，不視為錯誤。
    歷史版本曾包含管理者憑證；既有環境必須輪替密碼並撤銷 refresh token。
    安全原則見 AGENTS.md，任何文件或 log 都不得記錄實際值。
"""

import logging
import os
from typing import Sequence, Union

from alembic import op
import bcrypt
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "a9f4c2d1e8b7"
down_revision: Union[str, Sequence[str], None] = "f1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_ADMIN_EMAIL_ENV = "ADMIN_EMAIL"
_ADMIN_PASSWORD_ENV = "ADMIN_PASSWORD"
_ADMIN_DISPLAY_NAME = "Admin"

logger = logging.getLogger("alembic.runtime.migration")


def _admin_email() -> str:
    return os.environ.get(_ADMIN_EMAIL_ENV, "").strip()


def _admin_password() -> str:
    return os.environ.get(_ADMIN_PASSWORD_ENV, "")


def upgrade() -> None:
    """Initialize or refresh the management account in users."""
    email = _admin_email()
    password = _admin_password()

    if not email or not password:
        logger.info(
            "%s / %s not set; skipping admin user seed.",
            _ADMIN_EMAIL_ENV,
            _ADMIN_PASSWORD_ENV,
        )
        return

    bind = op.get_bind()
    hashed_password = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

    bind.execute(
        sa.text(
            """
            INSERT INTO users (email, hashed_password, display_name, is_active, email_verified)
            VALUES (:email, :hashed_password, :display_name, true, true)
            ON CONFLICT (email) DO UPDATE
            SET hashed_password = EXCLUDED.hashed_password,
                display_name = EXCLUDED.display_name,
                is_active = true,
                email_verified = true
            """
        ),
        {
            "email": email,
            "hashed_password": hashed_password,
            "display_name": _ADMIN_DISPLAY_NAME,
        },
    )
    logger.info("Admin user seeded / refreshed")


def downgrade() -> None:
    """Remove the seeded management account.

    僅供本機開發使用；正式環境採 forward-fix only 政策，不執行 downgrade。
    """
    email = _admin_email()

    if not email:
        logger.info("%s not set; skipping admin user removal.", _ADMIN_EMAIL_ENV)
        return

    bind = op.get_bind()
    bind.execute(sa.text("DELETE FROM users WHERE email = :email"), {"email": email})
