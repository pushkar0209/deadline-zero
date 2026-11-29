import uuid
from datetime import UTC, date, datetime, timedelta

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
async def test_p1_vault_radar_bids_notifications_dashboard_and_isolation(
    client: AsyncClient,
) -> None:
    password = "StrongPassword!2026"
    res_a = await client.post(
        "/api/v1/auth/register",
        json={
            "email": unique_email("p1-a"),
            "full_name": "Org A Lead",
            "password": password,
            "organization_name": "Nizam Tech Solutions",
        },
    )
    assert res_a.status_code == 201
    token_a = res_a.json()["access_token"]
    org_a = res_a.json()["memberships"][0]["organization_id"]

    res_b = await client.post(
        "/api/v1/auth/register",
        json={
            "email": unique_email("p1-b"),
            "full_name": "Org B Lead",
            "password": password,
            "organization_name": "Isolated Corp",
        },
    )
    assert res_b.status_code == 201
    token_b = res_b.json()["access_token"]

    # 1. Credential Vault: upload expiring credential v1 & v2
    soon_expiry = (date.today() + timedelta(days=10)).isoformat()
    cred_res = await client.post(
        f"/api/v1/organizations/{org_a}/credentials",
        headers={"Authorization": f"Bearer {token_a}"},
        data={
            "title": "ISO 27001 Certificate",
            "category": "iso_certificate",
            "issuer": "BSI",
            "expiry_date": soon_expiry,
        },
        files={"file": ("iso27001_v1.pdf", b"%PDF-1.4\nv1-data", "application/pdf")},
    )
    assert cred_res.status_code == 201, cred_res.text
    cred_id = cred_res.json()["id"]
    assert cred_res.json()["is_expiring_soon"] is True
    assert cred_res.json()["current_version"] == 1

    v2_res = await client.post(
        f"/api/v1/organizations/{org_a}/credentials/{cred_id}/versions",
        headers={"Authorization": f"Bearer {token_a}"},
        files={"file": ("iso27001_v2.pdf", b"%PDF-1.4\nv2-data", "application/pdf")},
    )
    assert v2_res.status_code == 201
    assert v2_res.json()["current_version"] == 2
    assert len(v2_res.json()["versions"]) == 2

    dl_v1 = await client.get(
        f"/api/v1/organizations/{org_a}/credentials/{cred_id}/download?version=1",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert dl_v1.status_code == 200
    assert dl_v1.content == b"%PDF-1.4\nv1-data"

    # 2. Opportunity Radar: unverified source rejected, official source allowed
    unofficial_src = await client.post(
        f"/api/v1/organizations/{org_a}/sources",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "name": "Unofficial Aggregator",
            "portal_url": "https://unofficial.example.com",
            "is_official": False,
        },
    )
    assert unofficial_src.status_code == 201
    bad_opp = await client.post(
        f"/api/v1/organizations/{org_a}/opportunities",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "source_id": unofficial_src.json()["id"],
            "external_reference": "UNVER-001",
            "title": "Unverified Tender",
            "category": "Universities",
            "issuing_authority": "Unknown",
            "original_url": "https://unofficial.example.com/1",
        },
    )
    assert bad_opp.status_code == 400

    official_src = await client.post(
        f"/api/v1/organizations/{org_a}/sources",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "name": "Telangana eProcurement",
            "portal_url": "https://tender.telangana.gov.in",
            "jurisdiction": "Telangana",
            "is_official": True,
        },
    )
    assert official_src.status_code == 201
    deadline_dt = (datetime.now(UTC) + timedelta(days=5)).isoformat()
    opp_res = await client.post(
        f"/api/v1/organizations/{org_a}/opportunities",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "source_id": official_src.json()["id"],
            "external_reference": "TG/HED/2026/555",
            "title": "State University Digital Library & LMS",
            "category": "Universities",
            "issuing_authority": "Telangana Higher Education",
            "state": "Telangana",
            "location": "Hyderabad",
            "original_url": "https://tender.telangana.gov.in/555",
            "submission_deadline": deadline_dt,
            "estimated_value_inr": "8500000.00",
        },
    )
    assert opp_res.status_code == 201, opp_res.text
    opp_id = opp_res.json()["id"]

    # Duplicate rejected
    dup_opp = await client.post(
        f"/api/v1/organizations/{org_a}/opportunities",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "source_id": official_src.json()["id"],
            "external_reference": "TG/HED/2026/555",
            "title": "Duplicate",
            "category": "Universities",
            "issuing_authority": "Telangana Higher Education",
            "original_url": "https://tender.telangana.gov.in/555",
        },
    )
    assert dup_opp.status_code == 409

    # Corrigendum extends deadline by 1 day (still within 7 days)
    new_deadline_dt = (datetime.now(UTC) + timedelta(days=6)).isoformat()
    corr_res = await client.post(
        f"/api/v1/organizations/{org_a}/opportunities/{opp_id}/corrigenda",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "title": "Corrigendum 1",
            "summary": "Submission deadline extended by 24 hours.",
            "new_submission_deadline": new_deadline_dt,
        },
    )
    assert corr_res.status_code == 201

    # Filter opportunities
    filtered = await client.get(
        f"/api/v1/organizations/{org_a}/opportunities?state=Telangana&keyword=Digital",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["tender_status"] == "corrigendum_issued"
    assert len(filtered.json()[0]["corrigenda"]) == 1

    # 3. Bid Workspace & Tasks
    bid_res = await client.post(
        f"/api/v1/organizations/{org_a}/bids",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "title": "TS Digital Library Bid",
            "opportunity_id": opp_id,
            "decision": "bid",
            "status": "in_preparation",
            "submission_deadline": new_deadline_dt,
        },
    )
    assert bid_res.status_code == 201
    bid_id = bid_res.json()["id"]

    task_res = await client.post(
        f"/api/v1/organizations/{org_a}/bids/{bid_id}/tasks",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"title": "Attach ISO 27001 copy", "credential_id": cred_id},
    )
    assert task_res.status_code == 201
    task_id = task_res.json()["id"]

    # 4. Dashboard metrics reflect live records
    dash1 = await client.get(
        f"/api/v1/organizations/{org_a}/dashboard",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert dash1.status_code == 200
    d1 = dash1.json()
    assert d1["total_opportunities"] == 1
    assert d1["upcoming_deadlines"] == 1
    assert d1["active_bids"] == 1
    assert d1["pending_documentation"] == 1
    assert d1["expiring_credentials"] == 1
    assert d1["unread_notifications"] >= 3

    # Mark task done & read a notification
    await client.patch(
        f"/api/v1/organizations/{org_a}/bids/{bid_id}/tasks/{task_id}",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"status": "done"},
    )
    notifs = await client.get(
        f"/api/v1/organizations/{org_a}/notifications?unread_only=true",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert notifs.status_code == 200
    first_notif_id = notifs.json()[0]["id"]
    read_res = await client.patch(
        f"/api/v1/organizations/{org_a}/notifications/{first_notif_id}/read",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert read_res.status_code == 200
    assert read_res.json()["is_read"] is True

    # 5. Tenant isolation: Org B blocked from all Org A P1 endpoints
    for path in [
        f"/api/v1/organizations/{org_a}/credentials",
        f"/api/v1/organizations/{org_a}/opportunities",
        f"/api/v1/organizations/{org_a}/bids",
        f"/api/v1/organizations/{org_a}/notifications",
        f"/api/v1/organizations/{org_a}/dashboard",
    ]:
        res = await client.get(path, headers={"Authorization": f"Bearer {token_b}"})
        assert res.status_code == 403
