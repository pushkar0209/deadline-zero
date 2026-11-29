import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.db.session import engine
from app.main import app


def unique_email(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}@example.in"


@pytest_asyncio.fixture
async def client():
    await engine.dispose()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client
    await engine.dispose()


@pytest.mark.asyncio
async def test_register_login_logout_and_password_reset(client: AsyncClient) -> None:
    email = unique_email("founder")
    password = "StrongPassword!2026"

    # 1. Register with initial organization
    reg_res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Priya Sharma",
            "password": password,
            "organization_name": "Hyderabad GovTech Solutions",
        },
    )
    assert reg_res.status_code == 201, reg_res.text
    reg_data = reg_res.json()
    assert reg_data["user"]["email"] == email
    assert len(reg_data["memberships"]) == 1
    assert reg_data["memberships"][0]["role"] == "owner"
    token = reg_data["access_token"]

    # 2. Duplicate registration returns 409
    dup_res = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Duplicate", "password": password},
    )
    assert dup_res.status_code == 409

    # 3. /auth/me returns user and memberships
    me_res = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["user"]["email"] == email

    # 4. Logout succeeds
    logout_res = await client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert logout_res.status_code == 200

    # 5. Password reset request & confirm
    reset_req = await client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": email},
    )
    assert reset_req.status_code == 200
    reset_token = reset_req.json()["reset_token"]
    assert reset_token

    new_password = "NewStrongPassword!2026"
    confirm_res = await client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": reset_token, "new_password": new_password},
    )
    assert confirm_res.status_code == 200

    # 6. Token cannot be reused
    reuse_res = await client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": reset_token, "new_password": "AnotherPassword!2026"},
    )
    assert reuse_res.status_code == 400

    # 7. Old password fails, new password succeeds
    old_login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert old_login.status_code == 401

    new_login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": new_password},
    )
    assert new_login.status_code == 200
    assert new_login.json()["user"]["email"] == email


@pytest.mark.asyncio
async def test_rbac_and_tenant_isolation(client: AsyncClient) -> None:
    owner_a_email = unique_email("owner-a")
    viewer_a_email = unique_email("viewer-a")
    owner_b_email = unique_email("owner-b")
    password = "StrongPassword!2026"

    # Register Owner A with Org A
    res_a = await client.post(
        "/api/v1/auth/register",
        json={
            "email": owner_a_email,
            "full_name": "Owner A",
            "password": password,
            "organization_name": "Alpha Systems Pvt Ltd",
        },
    )
    assert res_a.status_code == 201
    token_owner_a = res_a.json()["access_token"]
    org_a_id = res_a.json()["memberships"][0]["organization_id"]

    # Register Owner B with Org B
    res_b = await client.post(
        "/api/v1/auth/register",
        json={
            "email": owner_b_email,
            "full_name": "Owner B",
            "password": password,
            "organization_name": "Beta Cloud Services",
        },
    )
    assert res_b.status_code == 201
    token_owner_b = res_b.json()["access_token"]
    org_b_id = res_b.json()["memberships"][0]["organization_id"]

    # Register Viewer A (no org yet)
    res_v = await client.post(
        "/api/v1/auth/register",
        json={
            "email": viewer_a_email,
            "full_name": "Viewer A",
            "password": password,
        },
    )
    assert res_v.status_code == 201
    token_viewer_a = res_v.json()["access_token"]

    # Owner A invites Viewer A to Org A as viewer
    invite_res = await client.post(
        f"/api/v1/organizations/{org_a_id}/invitations",
        headers={"Authorization": f"Bearer {token_owner_a}"},
        json={"email": viewer_a_email, "role": "viewer"},
    )
    assert invite_res.status_code == 201
    invite_token = invite_res.json()["invite_token"]
    assert invite_token

    # Owner B cannot accept Viewer A's invitation (email mismatch -> 403)
    wrong_accept = await client.post(
        "/api/v1/organizations/invitations/accept",
        headers={"Authorization": f"Bearer {token_owner_b}"},
        json={"token": invite_token},
    )
    assert wrong_accept.status_code == 403

    # Viewer A accepts invitation
    accept_res = await client.post(
        "/api/v1/organizations/invitations/accept",
        headers={"Authorization": f"Bearer {token_viewer_a}"},
        json={"token": invite_token},
    )
    assert accept_res.status_code == 200
    assert accept_res.json()["id"] == org_a_id
    assert accept_res.json()["role"] == "viewer"

    # RBAC: Viewer A can read Org A and list members
    assert (
        await client.get(
            f"/api/v1/organizations/{org_a_id}",
            headers={"Authorization": f"Bearer {token_viewer_a}"},
        )
    ).status_code == 200
    members_res = await client.get(
        f"/api/v1/organizations/{org_a_id}/members",
        headers={"Authorization": f"Bearer {token_viewer_a}"},
    )
    assert members_res.status_code == 200
    assert len(members_res.json()) == 2

    # RBAC: Viewer A cannot update Org A, invite members, or view audit logs
    assert (
        await client.patch(
            f"/api/v1/organizations/{org_a_id}",
            headers={"Authorization": f"Bearer {token_viewer_a}"},
            json={"city": "Hyderabad"},
        )
    ).status_code == 403
    assert (
        await client.post(
            f"/api/v1/organizations/{org_a_id}/invitations",
            headers={"Authorization": f"Bearer {token_viewer_a}"},
            json={"email": unique_email("another"), "role": "viewer"},
        )
    ).status_code == 403
    assert (
        await client.get(
            f"/api/v1/organizations/{org_a_id}/audit-logs",
            headers={"Authorization": f"Bearer {token_viewer_a}"},
        )
    ).status_code == 403

    # Owner A updates Org A settings & promotes Viewer A to tender_manager
    patch_res = await client.patch(
        f"/api/v1/organizations/{org_a_id}",
        headers={"Authorization": f"Bearer {token_owner_a}"},
        json={"city": "Hyderabad", "state": "Telangana"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["city"] == "Hyderabad"

    viewer_member_id = next(
        m["id"] for m in members_res.json() if m["email"] == viewer_a_email
    )
    promote_res = await client.patch(
        f"/api/v1/organizations/{org_a_id}/members/{viewer_member_id}",
        headers={"Authorization": f"Bearer {token_owner_a}"},
        json={"role": "tender_manager"},
    )
    assert promote_res.status_code == 200
    assert promote_res.json()["role"] == "tender_manager"

    # Tenant isolation: Owner B only sees Org B, never Org A
    orgs_b = await client.get(
        "/api/v1/organizations",
        headers={"Authorization": f"Bearer {token_owner_b}"},
    )
    assert orgs_b.status_code == 200
    org_b_ids = [o["id"] for o in orgs_b.json()]
    assert org_b_id in org_b_ids
    assert org_a_id not in org_b_ids

    # Tenant isolation: Owner B is blocked from all Org A endpoints (403)
    assert (
        await client.get(
            f"/api/v1/organizations/{org_a_id}",
            headers={"Authorization": f"Bearer {token_owner_b}"},
        )
    ).status_code == 403
    assert (
        await client.patch(
            f"/api/v1/organizations/{org_a_id}",
            headers={"Authorization": f"Bearer {token_owner_b}"},
            json={"name": "Hijacked"},
        )
    ).status_code == 403
    assert (
        await client.get(
            f"/api/v1/organizations/{org_a_id}/members",
            headers={"Authorization": f"Bearer {token_owner_b}"},
        )
    ).status_code == 403
    assert (
        await client.get(
            f"/api/v1/organizations/{org_a_id}/audit-logs",
            headers={"Authorization": f"Bearer {token_owner_b}"},
        )
    ).status_code == 403
