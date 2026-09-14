"""Reshape the forum boards and reseed the labeled example articles."""

import sqlalchemy as sa

from alembic import op

revision = "b2e9c47d1f68"
down_revision = "c8f2a61d9e04"
branch_labels = None
depends_on = None

OLD_BOARDS = ("校園生活", "選課討論", "課業交流", "閒聊")
NEW_BOARDS = ("課業討論", "考古專區", "心情抒發", "瞎聊", "求職", "留學")
FORWARD_MAP = {"校園生活": "瞎聊", "選課討論": "課業討論", "課業交流": "課業討論", "閒聊": "瞎聊"}
BACKWARD_MAP = {"課業討論": "課業交流", "考古專區": "課業交流", "心情抒發": "校園生活", "瞎聊": "閒聊", "求職": "閒聊", "留學": "閒聊"}

OLD_EXAMPLES = [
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

NEW_EXAMPLES = [
    (
        "課業討論",
        "微積分期中寫到第三題就開始懷疑人生，只有我嗎",
        "這是一篇範例文章。\n\n寫到一半才發現自己在算的東西根本不存在。有沒有人想開讀書會？我負責帶飲料，你們負責帶腦袋。",
    ),
    (
        "課業討論",
        "徵演算法作業小隊，目標是死線前兩天寫完",
        "這是一篇範例文章。\n\n而不是死線前兩小時。有興趣的留言一下，我來開群，順便把上週的講義整理丟上去。",
    ),
    (
        "考古專區",
        "線性代數考古題，有人手上有去年的嗎",
        "這是一篇範例文章。\n\n聽說教授出題很愛重複，求分享一下（跪）。順便問問大家都怎麼整理考古題，資料夾還是筆記軟體？",
    ),
    (
        "心情抒發",
        "實驗做到晚上十點，回宿舍路上看到超大的月亮",
        "這是一篇範例文章。\n\n數據還是沒跑出來，但那一刻突然覺得沒那麼累了。你們最近有什麼撐下去的小理由？",
    ),
    (
        "瞎聊",
        "中央附近宵夜排行榜，我先開第一槍",
        "這是一篇範例文章。\n\n第一名永遠是那家一直在排隊的鹽酥雞，沒有人可以說服我。第二名開放投票，留言區見。",
    ),
    (
        "瞎聊",
        "宿舍網路在半夜三點最快，這是什麼玄學",
        "這是一篇範例文章。\n\n白天載個檔案要三分鐘，凌晨三秒鐘結束。是不是大家都睡了，只剩我還在熬夜。",
    ),
    (
        "求職",
        "暑期實習投了十家回三家，這樣算正常嗎",
        "這是一篇範例文章。\n\n想問大家履歷都寫多長，一頁派還是兩頁派？另外面試前你們都怎麼準備自我介紹的？",
    ),
    (
        "留學",
        "想申請研究所，但推薦信要怎麼開口拜託教授",
        "這是一篇範例文章。\n\n每次走到教授辦公室門口就自動轉彎。有前輩可以分享一下，第一句話到底該怎麼說嗎？",
    ),
]

posts = sa.table(
    "posts",
    sa.column("id", sa.Integer),
    sa.column("board", sa.String),
    sa.column("title", sa.String),
    sa.column("content", sa.Text),
    sa.column("is_demo", sa.Boolean),
)


def _reseed(mapping: dict[str, str], boards: tuple[str, ...], examples: list[tuple[str, str, str]]) -> None:
    # Seeded examples are disposable, but keep any that a real user has replied to.
    op.execute(
        sa.text("DELETE FROM posts WHERE is_demo AND NOT EXISTS (SELECT 1 FROM post_comments WHERE post_comments.post_id = posts.id)")
    )
    op.drop_constraint("ck_posts_board", "posts", type_="check")
    for old, new in mapping.items():
        op.execute(posts.update().where(posts.c.board == old).values(board=new))
    op.create_check_constraint("ck_posts_board", "posts", "board IN (%s)" % ", ".join(f"'{board}'" for board in boards))
    op.bulk_insert(posts, [{"board": board, "title": title, "content": content, "is_demo": True} for board, title, content in examples])


def upgrade() -> None:
    _reseed(FORWARD_MAP, NEW_BOARDS, NEW_EXAMPLES)


def downgrade() -> None:
    _reseed(BACKWARD_MAP, OLD_BOARDS, OLD_EXAMPLES)
