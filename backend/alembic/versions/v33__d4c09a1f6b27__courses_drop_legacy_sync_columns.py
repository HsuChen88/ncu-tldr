"""courses: drop external_id and the enrollment counters

Revision ID: d4c09a1f6b27
Revises: e5b82c4f9a17
Create Date: 2026-09-12

Note:
    ADR 0002 第 4 步（contract）。**必須落後於後端程式碼部署**，否則回滾至前一個
    應用 SHA 時舊程式仍會寫入這些欄位而失敗。

    limit_cnt / admit_cnt / wait_cnt 是選課人數快照，全專案只寫不讀：未進入
    CourseOut schema，前端亦無引用。external_id 的角色由 latest_external_id 接手
    （v29 已回填），差別在於後者不帶唯一約束，也不參與任何查詢。

    downgrade 只還原本 migration 移除的欄位；uq_courses_external_id 是 v30 移除的，
    由 v30 的 downgrade 負責重建，此處不得重複建立。

    external_id 由 latest_external_id 回填。多學期同步後 latest_external_id 不再
    唯一，因此 downgrade 僅適用於尚未跑過跨學期同步的環境（CI 的 downgrade 測試即
    屬此情形）；latest_external_id 為 NULL 的列以負的 id 填補，確保 NOT NULL 成立
    且不與真實 serialNo 相撞。
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d4c09a1f6b27"
down_revision: Union[str, Sequence[str], None] = "e5b82c4f9a17"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Drop the write-only counters and the demoted external_id."""
    op.drop_column("courses", "limit_cnt")
    op.drop_column("courses", "admit_cnt")
    op.drop_column("courses", "wait_cnt")
    op.drop_column("courses", "external_id")


def downgrade() -> None:
    """Downgrade schema."""
    op.add_column("courses", sa.Column("external_id", sa.Integer(), nullable=True))
    op.execute("UPDATE courses SET external_id = COALESCE(latest_external_id, -id)")
    op.alter_column("courses", "external_id", nullable=False)

    op.add_column("courses", sa.Column("limit_cnt", sa.Integer(), nullable=True))
    op.add_column(
        "courses",
        sa.Column("admit_cnt", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.add_column(
        "courses",
        sa.Column("wait_cnt", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
