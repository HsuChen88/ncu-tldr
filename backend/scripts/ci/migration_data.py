"""Load representative data, and verify it survived a migration.

Used by the CI job that upgrades from the previous head with data present. Uses the
project's own async driver rather than `psql`, so the same command runs on a developer
machine without a PostgreSQL client installed.

    uv run python scripts/ci/migration_data.py load
    uv run python scripts/ci/migration_data.py verify
"""

import asyncio
import os
import pathlib
import sys
import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

_SEED = pathlib.Path(__file__).with_name("representative_data.sql")


def _database_url() -> str:
    """Read DATABASE_URL directly rather than through app.config.

    This runs from scripts/ci/, where `app` is not on sys.path, and it has no use for
    the other required settings.
    """
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        sys.exit("DATABASE_URL must be set")
    return url


def _statements(sql: str) -> list[str]:
    """Split the seed file into single statements; asyncpg rejects multi-statement text.

    Comment lines are dropped first: a leading `--` block sits directly above the first
    INSERT, so filtering whole chunks by their first line would swallow that statement.
    """
    body = "\n".join(line for line in sql.splitlines() if not line.lstrip().startswith("--"))
    return [chunk.strip() for chunk in body.split(";") if chunk.strip()]


async def load() -> None:
    engine = create_async_engine(_database_url())
    async with engine.begin() as conn:
        for statement in _statements(_SEED.read_text(encoding="utf-8")):
            await conn.execute(text(statement))
        has_title = (
            await conn.execute(
                text("SELECT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='reviews' AND column_name='title')")
            )
        ).scalar_one()
        columns = (
            "id",
            "course_id",
            "user_id",
            "semester",
            "content",
            "gain",
            "high_score",
            "easiness",
            "teacher_style",
            "weekly_hours",
            "textbook",
            "is_deleted",
        )
        if has_title:
            columns += ("title",)
        reviews = [
            {
                "id": 1,
                "course_id": 1,
                "user_id": uuid.UUID("11111111-1111-4111-8111-111111111111"),
                "semester": "114-1",
                "title": "[114-1] 資料結構",
                "content": "全部項目都評了",
                "gain": 5,
                "high_score": 4,
                "easiness": 3,
                "teacher_style": 4,
                "weekly_hours": 6,
                "textbook": "課本 A",
                "is_deleted": False,
            },
            {
                "id": 2,
                "course_id": 1,
                "user_id": uuid.UUID("22222222-2222-4222-8222-222222222222"),
                "semester": "114-1",
                "title": "[114-1] 資料結構",
                "content": "只評了收穫",
                "gain": 4,
                "high_score": None,
                "easiness": None,
                "teacher_style": None,
                "weekly_hours": None,
                "textbook": None,
                "is_deleted": False,
            },
            {
                "id": 3,
                "course_id": 2,
                "user_id": uuid.UUID("11111111-1111-4111-8111-111111111111"),
                "semester": "114-1",
                "title": "[114-1] 演算法特論",
                "content": "已軟刪除",
                "gain": None,
                "high_score": None,
                "easiness": None,
                "teacher_style": None,
                "weekly_hours": None,
                "textbook": None,
                "is_deleted": True,
            },
        ]
        column_list = ", ".join(columns)
        bind_list = ", ".join(f":{column}" for column in columns)
        await conn.execute(text(f"INSERT INTO reviews ({column_list}) VALUES ({bind_list})"), reviews)
    await engine.dispose()
    print(f"loaded representative data from {_SEED.name}")


_CHECKS: list[tuple[str, str, int]] = [
    ("courses", "SELECT count(*) FROM courses", 2),
    ("reviews", "SELECT count(*) FROM reviews", 3),
    ("users", "SELECT count(*) FROM users", 2),
    ("comments", "SELECT count(*) FROM comments", 2),
    ("wishlist", "SELECT count(*) FROM wishlist", 1),
    # 只評部分項目的評價：未評欄位必須仍是 NULL，不能被 migration 補成 0
    (
        "partially rated review",
        "SELECT count(*) FROM reviews WHERE gain IS NOT NULL AND high_score IS NULL",
        1,
    ),
    ("soft-deleted review", "SELECT count(*) FROM reviews WHERE is_deleted", 1),
    ("threaded comment", "SELECT count(*) FROM comments WHERE parent_id IS NOT NULL", 1),
]


async def verify() -> None:
    engine = create_async_engine(_database_url())
    failures: list[str] = []
    async with engine.connect() as conn:
        for label, sql, expected in _CHECKS:
            actual = (await conn.execute(text(sql))).scalar_one()
            if actual < expected:
                failures.append(f"{label}: expected at least {expected}, found {actual}")
            else:
                print(f"ok  {label}: {actual}")

        invalid = (await conn.execute(text("SELECT count(*) FROM pg_index WHERE NOT indisvalid"))).scalar_one()
        if invalid:
            failures.append(f"invalid indexes after upgrade: {invalid}")
        else:
            print("ok  no invalid indexes")
    await engine.dispose()

    if failures:
        for failure in failures:
            print(f"::error::{failure}")
        sys.exit(1)
    print("representative data survived the upgrade")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "load":
        asyncio.run(load())
    elif command == "verify":
        asyncio.run(verify())
    else:
        sys.exit("usage: migration_data.py load|verify")
