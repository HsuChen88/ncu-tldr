"""Interrupted CREATE INDEX CONCURRENTLY leaves an invalid index behind.

These drive real DDL, because the behaviour under test is PostgreSQL's: an invalid
index satisfies IF NOT EXISTS, so a naive retry reports success and moves on.
"""

import pytest
import sqlalchemy as sa
from sqlalchemy.engine import Connection

from app.db.index_ops import create_index_concurrently

_TABLE = "idx_ops_probe"
_INDEX = "idx_ops_probe_col"
_DDL = f'CREATE INDEX CONCURRENTLY IF NOT EXISTS "{_INDEX}" ON "{_TABLE}" ("col")'

_VALIDITY = sa.text(
    """
    SELECT x.indisvalid
    FROM pg_index x
    JOIN pg_class i ON i.oid = x.indexrelid
    WHERE i.relname = :name
    """
)


def _indisvalid(conn: Connection) -> bool | None:
    return conn.execute(_VALIDITY, {"name": _INDEX}).scalar()


def _make_table(conn: Connection) -> None:
    conn.execute(sa.text(f'DROP TABLE IF EXISTS "{_TABLE}" CASCADE'))
    conn.execute(sa.text(f'CREATE TABLE "{_TABLE}" (id int, col text)'))
    conn.execute(sa.text(f"INSERT INTO \"{_TABLE}\" SELECT g, 'x' FROM generate_series(1, 20) g"))


def _leave_invalid_index(conn: Connection) -> None:
    """Reproduce what an interrupted concurrent build leaves behind."""
    conn.execute(sa.text(f"INSERT INTO \"{_TABLE}\" VALUES (1, 'dup')"))
    with pytest.raises(sa.exc.DBAPIError):
        conn.execute(sa.text(f'CREATE UNIQUE INDEX CONCURRENTLY "{_INDEX}" ON "{_TABLE}" ("id")'))


@pytest.fixture
async def autocommit(engine):
    """A connection in autocommit, the way alembic's autocommit_block runs migrations."""
    async with engine.connect() as conn:
        auto = await conn.execution_options(isolation_level="AUTOCOMMIT")
        yield auto
        await auto.run_sync(lambda c: c.execute(sa.text(f'DROP TABLE IF EXISTS "{_TABLE}" CASCADE')))


async def test_creates_the_index_on_a_clean_database(autocommit) -> None:
    def scenario(conn: Connection) -> None:
        _make_table(conn)
        create_index_concurrently(conn, _INDEX, _DDL)
        assert _indisvalid(conn) is True

    await autocommit.run_sync(scenario)


async def test_is_a_no_op_when_the_index_is_already_valid(autocommit) -> None:
    def scenario(conn: Connection) -> None:
        _make_table(conn)
        create_index_concurrently(conn, _INDEX, _DDL)
        create_index_concurrently(conn, _INDEX, _DDL)
        assert _indisvalid(conn) is True

    await autocommit.run_sync(scenario)


async def test_rebuilds_an_invalid_index_left_by_an_interrupted_build(autocommit) -> None:
    def scenario(conn: Connection) -> None:
        _make_table(conn)
        _leave_invalid_index(conn)
        assert _indisvalid(conn) is False

        create_index_concurrently(conn, _INDEX, _DDL)

        # Plain IF NOT EXISTS would have skipped and left indisvalid = false here.
        assert _indisvalid(conn) is True

    await autocommit.run_sync(scenario)


async def test_bare_if_not_exists_would_have_left_the_index_invalid(autocommit) -> None:
    """Pin the PostgreSQL behaviour the helper exists to work around."""

    def scenario(conn: Connection) -> None:
        _make_table(conn)
        _leave_invalid_index(conn)

        conn.execute(sa.text(_DDL))

        assert _indisvalid(conn) is False

    await autocommit.run_sync(scenario)
