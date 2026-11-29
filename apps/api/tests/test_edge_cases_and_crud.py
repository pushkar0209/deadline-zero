import uuid

import pymupdf
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.db.session import engine
from app.main import app


def unique_email(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}@example.in"


def build_turnover_fail_pdf() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text(
        (50, 72),
        "Minimum average annual turnover of Rs. 90 Lakh over the previous 3 financial years.",
    )
    return doc.tobytes()


@pytest_asyncio.fixture
async def client():
    await engine.dispose()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client
    await engine.dispose()


@pytest.mark.asyncio
async def test_full_crud_deletes_evidence_toggle_read_all_and_rbac(client: AsyncClient) -> None:
    password = "StrongPassword!2026"
    owner_email = unique_email("crud-owner")
    viewer_email = unique_email("crud-viewer")

    owner_res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": owner_email,
            "full_name": "Owner CRUD",
            "password": password,
            "organization_name": "CRUD Test Org",
        },
    )
    assert owner_res.status_code == 201
    token_owner = owner_res.json()["access_token"]
    org_id = owner_res.json()["memberships"][0]["organization_id"]

    viewer_res = await client.post(
        "/api/v1/auth/register",
        json={"email": viewer_email, "full_name": "Viewer CRUD", "password": password},
    )
    assert viewer_res.status_code == 201
    token_viewer = viewer_res.json()["access_token"]

    inv = await client.post(
        f"/api/v1/organizations/{org_id}/invitations",
        headers={"Authorization": f"Bearer {token_owner}"},
        json={"email": viewer_email, "role": "viewer"},
    )
    assert inv.status_code == 201
    accept = await client.post(
        "/api/v1/organizations/invitations/accept",
        headers={"Authorization": f"Bearer {token_viewer}"},
        json={"token": inv.json()["invite_token"]},
    )
    assert accept.status_code == 200

    # Last owner cannot be removed or demoted
    members = (
        await client.get(
            f"/api/v1/organizations/{org_id}/members",
            headers={"Authorization": f"Bearer {token_owner}"},
        )
    ).json()
    owner_member_id = next(m["id"] for m in members if m["email"] == owner_email)
    viewer_member_id = next(m["id"] for m in members if m["email"] == viewer_email)

    assert (
        await client.patch(
            f"/api/v1/organizations/{org_id}/members/{owner_member_id}",
            headers={"Authorization": f"Bearer {token_owner}"},
            json={"role": "admin"},
        )
    ).status_code == 400
    assert (
        await client.delete(
            f"/api/v1/organizations/{org_id}/members/{owner_member_id}",
            headers={"Authorization": f"Bearer {token_owner}"},
        )
    ).status_code == 400

    # Viewer is blocked (403) on all write endpoints across P0 & P1
    assert (
        await client.post(
            f"/api/v1/organizations/{org_id}/sources",
            headers={"Authorization": f"Bearer {token_viewer}"},
            json={"name": "Portal", "portal_url": "https://gov.in", "is_official": True},
        )
    ).status_code == 403
    assert (
        await client.post(
            f"/api/v1/organizations/{org_id}/bids",
            headers={"Authorization": f"Bearer {token_viewer}"},
            json={"title": "Viewer Bid"},
        )
    ).status_code == 403
    assert (
        await client.post(
            f"/api/v1/organizations/{org_id}/credentials",
            headers={"Authorization": f"Bearer {token_viewer}"},
            data={"title": "Cert", "category": "iso_certificate"},
            files={"file": ("cert.pdf", b"%PDF-1.4\ntest", "application/pdf")},
        )
    ).status_code == 403
    assert (
        await client.post(
            f"/api/v1/organizations/{org_id}/tenders",
            headers={"Authorization": f"Bearer {token_viewer}"},
            files={"file": ("t.pdf", build_turnover_fail_pdf(), "application/pdf")},
        )
    ).status_code == 403

    # Company DNA evidence toggle & delete
    svc = await client.post(
        f"/api/v1/organizations/{org_id}/company-dna/services",
        headers={"Authorization": f"Bearer {token_owner}"},
        json={"category": "LMS"},
    )
    assert svc.status_code == 201
    svc_id = svc.json()["id"]

    ev_res = await client.patch(
        f"/api/v1/organizations/{org_id}/company-dna/services/{svc_id}/evidence",
        headers={"Authorization": f"Bearer {token_owner}"},
        json={"evidence_status": "verified"},
    )
    assert ev_res.status_code == 200
    assert ev_res.json()["evidence_status"] == "verified"

    del_svc = await client.delete(
        f"/api/v1/organizations/{org_id}/company-dna/services/{svc_id}",
        headers={"Authorization": f"Bearer {token_owner}"},
    )
    assert del_svc.status_code == 204

    # Turnover FAIL scenario (3 years averaging 30L vs 90L required)
    for fy in ("2023-24", "2024-25", "2025-26"):
        await client.post(
            f"/api/v1/organizations/{org_id}/company-dna/financials",
            headers={"Authorization": f"Bearer {token_owner}"},
            json={
                "financial_year": fy,
                "annual_turnover_inr": "3000000.00",
                "audited_statement_available": True,
                "evidence_status": "verified",
            },
        )
    tender = await client.post(
        f"/api/v1/organizations/{org_id}/tenders",
        headers={"Authorization": f"Bearer {token_owner}"},
        files={"file": ("fail_tender.pdf", build_turnover_fail_pdf(), "application/pdf")},
    )
    assert tender.status_code == 201
    tender_id = tender.json()["id"]

    eval_res = await client.post(
        f"/api/v1/organizations/{org_id}/tenders/{tender_id}/evaluate",
        headers={"Authorization": f"Bearer {token_owner}"},
    )
    assert eval_res.status_code == 200
    fin_assess = next(a for a in eval_res.json()["assessments"] if a["category"] == "financial")
    assert fin_assess["status"] == "FAIL"

    # Delete tender
    assert (
        await client.delete(
            f"/api/v1/organizations/{org_id}/tenders/{tender_id}",
            headers={"Authorization": f"Bearer {token_owner}"},
        )
    ).status_code == 204

    # Credential upload + delete
    cred = await client.post(
        f"/api/v1/organizations/{org_id}/credentials",
        headers={"Authorization": f"Bearer {token_owner}"},
        data={"title": "GST Cert", "category": "gst_certificate"},
        files={"file": ("gst.pdf", b"%PDF-1.4\ngst", "application/pdf")},
    )
    assert cred.status_code == 201
    assert (
        await client.delete(
            f"/api/v1/organizations/{org_id}/credentials/{cred.json()['id']}",
            headers={"Authorization": f"Bearer {token_owner}"},
        )
    ).status_code == 204

    # Bid + task create -> delete task -> mark all notifications read -> delete bid
    bid = await client.post(
        f"/api/v1/organizations/{org_id}/bids",
        headers={"Authorization": f"Bearer {token_owner}"},
        json={"title": "Bid To Delete"},
    )
    assert bid.status_code == 201
    bid_id = bid.json()["id"]
    task = await client.post(
        f"/api/v1/organizations/{org_id}/bids/{bid_id}/tasks",
        headers={"Authorization": f"Bearer {token_owner}"},
        json={"title": "Task To Delete", "assignee_user_id": owner_res.json()["user"]["id"]},
    )
    assert task.status_code == 201
    assert (
        await client.delete(
            f"/api/v1/organizations/{org_id}/bids/{bid_id}/tasks/{task.json()['id']}",
            headers={"Authorization": f"Bearer {token_owner}"},
        )
    ).status_code == 204
    assert (
        await client.delete(
            f"/api/v1/organizations/{org_id}/bids/{bid_id}",
            headers={"Authorization": f"Bearer {token_owner}"},
        )
    ).status_code == 204

    read_all = await client.post(
        f"/api/v1/organizations/{org_id}/notifications/read-all",
        headers={"Authorization": f"Bearer {token_owner}"},
    )
    assert read_all.status_code == 200
    assert read_all.json()["marked_read"] >= 1

    unread_after = await client.get(
        f"/api/v1/organizations/{org_id}/notifications?unread_only=true",
        headers={"Authorization": f"Bearer {token_owner}"},
    )
    assert unread_after.status_code == 200
    assert unread_after.json() == []

    # Remove viewer member and verify audit logs
    assert (
        await client.delete(
            f"/api/v1/organizations/{org_id}/members/{viewer_member_id}",
            headers={"Authorization": f"Bearer {token_owner}"},
        )
    ).status_code == 204

    logs = await client.get(
        f"/api/v1/organizations/{org_id}/audit-logs",
        headers={"Authorization": f"Bearer {token_owner}"},
    )
    assert logs.status_code == 200
    actions = {entry["action"] for entry in logs.json()}
    assert "tender.deleted" in actions
    assert "vault.credential_deleted" in actions
    assert "member.removed" in actions
