from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token
from app.models.system_maintenance import SystemMaintenance
from app.models.user import User
from app.services.system_maintenance_service import maintenance_is_active


@pytest.fixture(autouse=True)
async def clear_policy(db: AsyncSession):
    yield
    await db.execute(delete(SystemMaintenance))
    await db.commit()


async def admin_login(client: AsyncClient, db: AsyncSession, verification_token) -> None:
    email = f"{uuid4().int % 1_000_000_000:09d}@cc.ncu.edu.tw"
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "pass123", "displayName": "Test Admin"},
    )
    assert response.status_code == 200
    response = await client.get("/api/v1/auth/verify-email", params={"token": verification_token()})
    assert response.status_code == 200
    await db.execute(text("UPDATE users SET is_admin = true WHERE email = :email"), {"email": email})
    await db.commit()


@pytest.mark.asyncio
async def test_only_admin_can_change_maintenance(client: AsyncClient, db: AsyncSession, verification_token):
    payload = {"mode": "manual", "startsAt": None, "endsAt": None}
    assert (await client.put("/api/v1/admin/maintenance", json=payload)).status_code == 401
    await admin_login(client, db, verification_token)
    response = await client.put("/api/v1/admin/maintenance", json=payload)
    assert response.status_code == 200
    assert response.json()["active"] is True
    assert response.json()["updatedBy"] is not None
    row = await db.scalar(select(SystemMaintenance))
    assert row is not None and row.mode == "manual"


@pytest.mark.asyncio
async def test_manual_mode_blocks_guest_but_keeps_admin_access(client: AsyncClient, db: AsyncSession, verification_token):
    await admin_login(client, db, verification_token)
    assert (await client.put("/api/v1/admin/maintenance", json={"mode": "manual"})).status_code == 200
    assert (await client.get("/api/v1/courses")).status_code != 503
    assert (await client.get("/api/v1/maintenance")).json()["active"] is True

    client.cookies.clear()
    blocked = await client.get("/api/v1/courses")
    assert blocked.status_code == 503
    assert blocked.json()["code"] == "SYSTEM_MAINTENANCE"
    assert blocked.headers["Retry-After"] == "60"
    assert (await client.get("/health")).status_code == 200

    student = User(email=f"{uuid4().int % 1_000_000_000:09d}@cc.ncu.edu.tw", hashed_password="synthetic-hash", display_name="Student")
    db.add(student)
    await db.commit()
    client.cookies.set("access_token", create_access_token(str(student.id)))
    assert (await client.get("/api/v1/courses")).status_code == 503
    assert (await client.get("/api/v1/admin/maintenance")).status_code == 403


@pytest.mark.asyncio
async def test_scheduled_mode_and_validation(client: AsyncClient, db: AsyncSession, verification_token):
    await admin_login(client, db, verification_token)
    now = datetime.now(UTC)
    start = now + timedelta(hours=1)
    end = now + timedelta(hours=2)
    response = await client.put(
        "/api/v1/admin/maintenance",
        json={"mode": "scheduled", "startsAt": start.isoformat(), "endsAt": end.isoformat()},
    )
    assert response.status_code == 200
    assert response.json()["active"] is False
    assert response.json()["startsAt"] is not None

    row = await db.scalar(select(SystemMaintenance))
    assert not maintenance_is_active(row, start - timedelta(seconds=1))
    assert maintenance_is_active(row, start)
    assert maintenance_is_active(row, end - timedelta(seconds=1))
    assert not maintenance_is_active(row, end)

    bad = await client.put(
        "/api/v1/admin/maintenance",
        json={"mode": "scheduled", "startsAt": end.isoformat(), "endsAt": start.isoformat()},
    )
    assert bad.status_code == 422
    assert (await client.get("/api/v1/admin/maintenance")).json()["startsAt"] == response.json()["startsAt"]


@pytest.mark.asyncio
async def test_turning_off_clears_schedule(client: AsyncClient, db: AsyncSession, verification_token):
    await admin_login(client, db, verification_token)
    now = datetime.now(UTC)
    await client.put(
        "/api/v1/admin/maintenance",
        json={"mode": "scheduled", "startsAt": now.isoformat(), "endsAt": (now + timedelta(hours=1)).isoformat()},
    )
    admin_token = client.cookies.get("access_token")
    client.cookies.clear()
    assert (await client.get("/api/v1/courses")).status_code == 503
    assert admin_token is not None
    client.cookies.set("access_token", admin_token)
    response = await client.put("/api/v1/admin/maintenance", json={"mode": "off"})
    assert response.status_code == 200
    assert response.json()["active"] is False
    assert response.json()["startsAt"] is None
    assert (await client.get("/api/v1/courses")).status_code != 503
