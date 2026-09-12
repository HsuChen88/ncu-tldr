"""courses: replace class_no/external_id uniques with (class_no, teacher_key)

Revision ID: a6f39d5c81b4
Revises: c1a4e7b20d38
Create Date: 2026-09-12

Note:
    ADR 0002 第 2 步。課程身分改為 (class_no, teacher_key)。

    移除 uq_courses_external_id 是本次同步修正的核心：serialNo 每學期重編，實測
    兩份快照中共同出現的 1961 個 serialNo 有 1922 個指向不同課程，以它為衝突鍵
    會讓新學期的課程覆寫到毫不相干的既有列上。

    新約束先建立、舊約束後移除，中途若失敗不會留下沒有任何唯一性保護的 courses。
"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a6f39d5c81b4"
down_revision: Union[str, Sequence[str], None] = "c1a4e7b20d38"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# UNIQUE(class_no) 由 v2 以匿名約束建立，Postgres 依慣例命名為 <table>_<column>_key。
_LEGACY_CLASS_NO_UNIQUE = "courses_class_no_key"


def upgrade() -> None:
    """Swap the course identity constraint."""
    op.create_unique_constraint(
        "uq_courses_class_no_teacher_key",
        "courses",
        ["class_no", "teacher_key"],
    )
    op.drop_constraint(_LEGACY_CLASS_NO_UNIQUE, "courses", type_="unique")
    op.drop_constraint("uq_courses_external_id", "courses", type_="unique")


def downgrade() -> None:
    """Downgrade schema."""
    op.create_unique_constraint("uq_courses_external_id", "courses", ["external_id"])
    op.create_unique_constraint(_LEGACY_CLASS_NO_UNIQUE, "courses", ["class_no"])
    op.drop_constraint("uq_courses_class_no_teacher_key", "courses", type_="unique")
