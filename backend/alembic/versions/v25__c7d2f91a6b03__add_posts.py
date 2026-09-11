"""Add forum posts and clearly labeled example articles."""

import sqlalchemy as sa

from alembic import op

revision = "c7d2f91a6b03"
down_revision = "b8c1d4e70f39"
branch_labels = None
depends_on = None


def upgrade() -> None:
    posts = op.create_table(
        "posts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("board", sa.String(32), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("board IN ('校園生活', '選課討論', '課業交流', '閒聊')", name="ck_posts_board"),
        sa.CheckConstraint("length(trim(title)) BETWEEN 1 AND 120", name="ck_posts_title"),
        sa.CheckConstraint("length(trim(content)) BETWEEN 1 AND 10000", name="ck_posts_content"),
    )
    op.create_index("idx_posts_created_id", "posts", ["created_at", "id"])
    op.create_index("idx_posts_board_created_id", "posts", ["board", "created_at", "id"])
    examples = [
        (
            "校園生活",
            "在中央，找到你的日常小確幸",
            "這是一篇範例文章。\n\n下課後散步、找個安靜的角落看書，或和朋友一起吃晚餐。你最喜歡校園裡的哪個地方？歡迎在校園生活板分享你的發現。",
        ),
        (
            "選課討論",
            "新學期的課表，你會怎麼安排？",
            "這是一篇範例文章。\n\n必修、選修和通識之間，怎麼保留休息與自習的時間？可以在這裡分享排課心得，也別忘了到首頁查看課程評價。",
        ),
        (
            "課業交流",
            "一起讀書，讓難題多一種解法",
            "這是一篇範例文章。\n\n想找讀書夥伴，或分享筆記整理的方法？發文時可以寫下科目、想討論的主題與學習目標，讓有相同興趣的同學找到你。",
        ),
        (
            "閒聊",
            "今天有什麼想分享的小事？",
            "這是一篇範例文章。\n\n一本好書、一首最近重播的歌，或一件讓你笑出來的小事。這裡是課業之外，和大家聊聊天的地方。",
        ),
    ]
    op.bulk_insert(posts, [{"board": board, "title": title, "content": content, "is_demo": True} for board, title, content in examples])


def downgrade() -> None:
    op.drop_table("posts")
