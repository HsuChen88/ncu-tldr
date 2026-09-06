"""Helpers for building indexes with CREATE INDEX CONCURRENTLY.

Kept out of the migration files so the behaviour has one definition and one test.
It carries no schema knowledge, only the DDL plumbing that every concurrent-index
migration needs.
"""

import sqlalchemy as sa
from sqlalchemy.engine import Connection

_INVALID_INDEX_SQL = sa.text(
    """
    SELECT 1
    FROM pg_index x
    JOIN pg_class i ON i.oid = x.indexrelid
    WHERE i.relname = :name AND NOT x.indisvalid
    """
)

_INDEX_VALIDITY_SQL = sa.text(
    """
    SELECT x.indisvalid
    FROM pg_index x
    JOIN pg_class i ON i.oid = x.indexrelid
    WHERE i.relname = :name
    """
)


def create_index_concurrently(bind: Connection, name: str, ddl: str) -> None:
    """Build one index, first clearing a leftover invalid index of the same name.

    ``CREATE INDEX CONCURRENTLY`` cannot run in a transaction, so an interrupted build
    leaves the half-built index behind while ``alembic_version`` stays put. Adding
    ``IF NOT EXISTS`` is not enough to make the retry safe: PostgreSQL treats an
    existing *invalid* index as "already there", emits a notice, and reports success --
    so the migration advances while the planner can never use that index.

    Drop the same-named index first, but only once ``pg_index.indisvalid`` has
    confirmed it is invalid, never a healthy one. Then assert the rebuilt index really
    came out valid, so a failure stops the migration instead of passing silently.

    The caller must already be in an autocommit block. An in-flight
    ``CREATE INDEX CONCURRENTLY`` in another session also reads as invalid while it
    builds, so this must not run concurrently with itself; AGENTS.md requires
    deployments to be serialized.
    """
    if bind.execute(_INVALID_INDEX_SQL, {"name": name}).scalar() is not None:
        bind.execute(sa.text(f'DROP INDEX CONCURRENTLY IF EXISTS "{name}"'))

    bind.execute(sa.text(ddl))

    if bind.execute(_INDEX_VALIDITY_SQL, {"name": name}).scalar() is not True:
        raise RuntimeError(
            f"index {name!r} is missing or invalid after CREATE INDEX CONCURRENTLY; inspect pg_index.indisvalid before retrying"
        )
