"""departments: drop the unique constraint on name

Revision ID: f7a1b9d0c452
Revises: d4c09a1f6b27
Create Date: 2026-09-12

Note:
    departments.code 才是自然鍵，name 的唯一性從未成立，只是舊快照剛好沒有反例。
    115-1 快照出現兩組同名而不同代碼、分屬不同學院的系所：

        生命科學系              deptI1I2004I0 (理學院) / deptI1I8001I0 (生醫理工學院)
        認知神經科學研究所碩士班  deptI1I2215I0 (理學院) / deptI1I8205I0 (生醫理工學院)

    系所在學院之間移轉期間會同時掛在兩邊，這是來源端的正常狀態。保留此約束會讓
    同步在寫入 departments 時就整批失敗。

    colleges 本來就只有 uq_colleges_code、沒有對應的 name 約束，移除後兩表一致。
    沒有任何查詢依賴 name 的唯一性（search_service 用 ILIKE，course_service 取單一
    系所名）。
"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f7a1b9d0c452"
down_revision: Union[str, Sequence[str], None] = "d4c09a1f6b27"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Drop the over-constrained department name uniqueness."""
    op.drop_constraint("uq_departments_name", "departments", type_="unique")


def downgrade() -> None:
    """Downgrade schema.

    重建會在已含同名系所的資料庫上失敗，此時須先合併或移除重複列。
    """
    op.create_unique_constraint("uq_departments_name", "departments", ["name"])
