"""courses: add identity columns and syllabus

Revision ID: c1a4e7b20d38
Revises: d3f8b219a47c
Create Date: 2026-09-12

Note:
    ADR 0002 第 1 步（expand）。只新增欄位並回填，不動任何約束，因此前一個應用
    SHA 仍可正常運作。

    syllabus_* 三欄來自快照格式 3.0.0 新增的 syllabus 物件，舊快照沒有這份資料，
    故全部 nullable 且無回填來源，留白即可。

    teacher_key 由 course_teachers 的教師姓名回填：trim、去重、字典序排序、以 '|'
    串接，必須與 app/services/sync_courses.py 的計算完全一致，否則下一次同步會把
    既有課程視為新課程而重新插入。

    現行資料每個 class_no 僅一列，故回填後 (class_no, teacher_key) 必然唯一；
    唯一約束在下一個 migration 才建立。
"""

import logging
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c1a4e7b20d38"
down_revision: Union[str, Sequence[str], None] = "d3f8b219a47c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

logger = logging.getLogger("alembic.runtime.migration")

# string_agg 需要排序後才串接，且 DISTINCT 與 ORDER BY 必須作用於同一運算式，
# 因此先在子查詢中去重再聚合。btrim 對齊 Python 端的 str.strip()。
_BACKFILL_TEACHER_KEY = """
UPDATE courses c
SET teacher_key = COALESCE(k.teacher_key, '')
FROM (
    SELECT course_id, string_agg(name, '|' ORDER BY name) AS teacher_key
    FROM (
        SELECT DISTINCT ct.course_id, btrim(t.name) AS name
        FROM course_teachers ct
        JOIN teachers t ON t.id = ct.teacher_id
        WHERE btrim(t.name) <> ''
    ) AS distinct_names
    GROUP BY course_id
) AS k
WHERE c.id = k.course_id
"""

# class_no 形如 "PE1022-A"；以最後一個 '-' 切分。來源資料實測 4333 筆全部含分隔符，
# 但仍保留無分隔符時的退化行為：整串視為課號，班別為空字串。
_BACKFILL_CODE_AND_SECTION = """
UPDATE courses
SET subject_code = CASE
        WHEN position('-' in class_no) = 0 THEN class_no
        ELSE left(class_no, length(class_no) - position('-' in reverse(class_no)))
    END,
    section = CASE
        WHEN position('-' in class_no) = 0 THEN ''
        ELSE right(class_no, position('-' in reverse(class_no)) - 1)
    END
"""


def upgrade() -> None:
    """Add the identity columns and backfill them from existing rows."""
    op.add_column("courses", sa.Column("subject_code", sa.Text(), nullable=True))
    op.add_column("courses", sa.Column("section", sa.Text(), nullable=True))
    op.add_column("courses", sa.Column("teacher_key", sa.Text(), nullable=True))
    op.add_column("courses", sa.Column("latest_external_id", sa.Integer(), nullable=True))
    op.add_column("courses", sa.Column("syllabus_objectives", sa.Text(), nullable=True))
    op.add_column("courses", sa.Column("syllabus_content", sa.Text(), nullable=True))
    op.add_column("courses", sa.Column("syllabus_grading", sa.Text(), nullable=True))

    bind = op.get_bind()

    bind.execute(sa.text("UPDATE courses SET latest_external_id = external_id"))

    result = bind.execute(sa.text(_BACKFILL_CODE_AND_SECTION))
    logger.info("Backfilled subject_code/section for %s course(s).", result.rowcount)

    # 沒有任何教師的課程不會被 UPDATE ... FROM 命中，先給空字串再套用回填。
    bind.execute(sa.text("UPDATE courses SET teacher_key = ''"))
    result = bind.execute(sa.text(_BACKFILL_TEACHER_KEY))
    logger.info("Backfilled teacher_key for %s course(s) with teachers.", result.rowcount)

    op.alter_column("courses", "subject_code", nullable=False)
    op.alter_column("courses", "section", nullable=False)
    op.alter_column("courses", "teacher_key", nullable=False)

    op.create_index("idx_courses_subject_code", "courses", ["subject_code"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("idx_courses_subject_code", table_name="courses")
    op.drop_column("courses", "syllabus_grading")
    op.drop_column("courses", "syllabus_content")
    op.drop_column("courses", "syllabus_objectives")
    op.drop_column("courses", "latest_external_id")
    op.drop_column("courses", "teacher_key")
    op.drop_column("courses", "section")
    op.drop_column("courses", "subject_code")
