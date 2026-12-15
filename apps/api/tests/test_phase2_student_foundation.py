import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.db.session import engine
from app.main import app


def unique_email(prefix: str) -> str:
    return f"{prefix}.{uuid.uuid4().hex[:10]}@example.in"


@pytest_asyncio.fixture
async def client():
    await engine.dispose()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client
    await engine.dispose()


@pytest.mark.asyncio
async def test_student_registration_initializes_profile_and_dashboard(client: AsyncClient) -> None:
    email = unique_email("student")
    password = "StudentPass!2026"

    reg_res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Aarav Verma",
            "password": password,
        },
    )
    assert reg_res.status_code == 201, reg_res.text
    reg_data = reg_res.json()
    assert reg_data["user"]["role"] == "student"
    assert reg_data["user"]["is_verified"] is False
    assert reg_data["memberships"] == []
    token = reg_data["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    dash_res = await client.get("/api/v1/student/dashboard", headers=headers)
    assert dash_res.status_code == 200, dash_res.text
    dash = dash_res.json()
    assert dash["user"]["email"] == email
    assert dash["user"]["role"] == "student"
    assert dash["onboarding_completed"] is False
    assert dash["profile_completeness"] == 0
    assert dash["metrics"]["matching_opportunities"] == 0

    notif_res = await client.get("/api/v1/student/notifications", headers=headers)
    assert notif_res.status_code == 200
    assert notif_res.json() == []
