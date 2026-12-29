import os
import uuid
from collections.abc import Callable
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.models  # noqa: F401 — register all ORM models with Base
from app.db.base import Base
from app.db.deps import get_db
from app.deps.arq import get_arq
from app.models.course import Course
from app.models.user import User
from main import app

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@127.0.0.1:5432/ncu_tldr_test",
)

EMAIL_TASK_NAME = "send_verification_email_task"

_ENUM_SETUP_SQL = """
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'course_type_enum') THEN
        CREATE TYPE course_type_enum AS ENUM ('REQUIRED', 'ELECTIVE');
    END IF;
END$$;
"""


@pytest_asyncio.fixture(loop_scope="session", scope="session")
async def engine():
    """Create tables once per test session and tear them down afterward."""
    eng = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with eng.begin() as conn:
        await conn.execute(text(_ENUM_SETUP_SQL))
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await eng.dispose()


@pytest_asyncio.fixture
async def db(engine):
    """Raw AsyncSession for repository-level tests — always rolls back after each test."""
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session
        await session.rollback()


@pytest.fixture
def fake_arq() -> AsyncMock:
    """Stand-in for the Arq pool: records enqueued jobs instead of reaching Redis."""
    return AsyncMock()


@pytest.fixture
def verification_token(fake_arq: AsyncMock) -> Callable[[], str]:
    """Read the verification token out of the most recently enqueued email job.

    Registration no longer sends mail inline; it enqueues
    ``send_verification_email_task(email, token)`` on Arq, so tests that need the
    token read it back from the recorded enqueue call.
    """

    def _token() -> str:
        for call in reversed(fake_arq.enqueue_job.await_args_list):
            if call.args and call.args[0] == EMAIL_TASK_NAME:
                return call.args[2]
        raise AssertionError(f"no {EMAIL_TASK_NAME} job was enqueued")

    return _token


@pytest_asyncio.fixture
async def client(engine, fake_arq: AsyncMock, monkeypatch: pytest.MonkeyPatch) -> AsyncClient:
    """Each test gets fresh DB sessions (one per request) with auto-commit on success."""
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr("app.core.maintenance_middleware.async_session", session_factory)

    async def override_get_db():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_arq] = lambda: fake_arq
    # /health reads the pool off app.state instead of the dependency.
    app.state.arq = fake_arq
    transport = ASGITransport(app=app)
    # https so httpx keeps sending the Secure auth cookies back on later requests.
    async with AsyncClient(transport=transport, base_url="https://testserver") as ac:
        yield ac
    app.dependency_overrides.clear()
    del app.state.arq


async def _login(client: AsyncClient, verification_token: Callable[[], str]) -> str:
    email = f"{str(uuid.uuid4().int % 1_000_000_000).zfill(9)}@cc.ncu.edu.tw"
    resp = await client.post("/api/v1/auth/register", json={"email": email, "password": "pass123", "displayName": "adm"})
    assert resp.status_code == 200
    assert (await client.get("/api/v1/auth/verify-email", params={"token": verification_token()})).status_code == 200
    return email


@pytest_asyncio.fixture
async def admin(client: AsyncClient, db: AsyncSession, verification_token: Callable[[], str]) -> User:
    email = await _login(client, verification_token)
    await db.execute(text("UPDATE users SET is_admin = true WHERE email = :e"), {"e": email})
    await db.commit()
    return (await db.execute(select(User).where(User.email == email))).scalar_one()


@pytest_asyncio.fixture
async def world(db: AsyncSession) -> dict:
    """A course, an author, and helpers' raw material."""
    course = Course(
        class_no=f"ADM-{uuid.uuid4()}",
        subject_code="ADM",
        section="A",
        teacher_key="",
        title="Admin course",
        credit=3,
        course_type="ELECTIVE",
    )
    author = User(email=f"{uuid.uuid4().hex[:8]}@cc.ncu.edu.tw", hashed_password="x", display_name="author", email_verified=True)
    db.add_all([course, author])
    await db.commit()
    return {"course_id": course.id, "author_id": author.id}


@pytest.fixture
def enabled_forum_routes():
    """Exercise retained forum behavior without enabling production routes."""
    from app.api.v1.endpoints import post_comments, posts

    original_routes = list(app.router.routes)
    app.include_router(posts.router, prefix="/api/v1/posts")
    app.include_router(post_comments.router, prefix="/api/v1/posts")
    try:
        yield
    finally:
        app.router.routes[:] = original_routes
