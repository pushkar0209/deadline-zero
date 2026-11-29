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
async def test_company_dna_crud_calculations_and_isolation(client: AsyncClient) -> None:
    password = "StrongPassword!2026"
    owner_email = unique_email("dna-owner")
    viewer_email = unique_email("dna-viewer")
    other_owner_email = unique_email("dna-other")

    # 1. Register Owner + Org A
    res_a = await client.post(
        "/api/v1/auth/register",
        json={
            "email": owner_email,
            "full_name": "Ananya Rao",
            "password": password,
            "organization_name": "Deccan EduTech Pvt Ltd",
        },
    )
    assert res_a.status_code == 201
    token_a = res_a.json()["access_token"]
    org_a = res_a.json()["memberships"][0]["organization_id"]

    # 2. Register Other Owner + Org B
    res_b = await client.post(
        "/api/v1/auth/register",
        json={
            "email": other_owner_email,
            "full_name": "Rohan Verma",
            "password": password,
            "organization_name": "Other Vendor Corp",
        },
    )
    assert res_b.status_code == 201
    token_b = res_b.json()["access_token"]

    # 3. Invite and onboard Viewer into Org A
    res_v = await client.post(
        "/api/v1/auth/register",
        json={"email": viewer_email, "full_name": "Viewer User", "password": password},
    )
    assert res_v.status_code == 201
    token_v = res_v.json()["access_token"]

    inv = await client.post(
        f"/api/v1/organizations/{org_a}/invitations",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"email": viewer_email, "role": "viewer"},
    )
    assert inv.status_code == 201
    accept = await client.post(
        "/api/v1/organizations/invitations/accept",
        headers={"Authorization": f"Bearer {token_v}"},
        json={"token": inv.json()["invite_token"]},
    )
    assert accept.status_code == 200

    # 4. Upsert Company Profile
    prof_res = await client.put(
        f"/api/v1/organizations/{org_a}/company-dna/profile",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "registered_name": "Deccan EduTech Private Limited",
            "website": "https://deccan-edutech.in",
            "registration_number": "U72900TG2020PTC140123",
            "gstin": "36AABCD1234E1Z5",
            "pan": "AABCD1234E",
            "registered_office": "Madhapur, Hyderabad, Telangana",
            "incorporation_year": 2020,
            "employee_strength": 28,
            "company_size": "11-50",
        },
    )
    assert prof_res.status_code == 200
    assert prof_res.json()["gstin"] == "36AABCD1234E1Z5"

    # 5. Add Technical Capability / Service
    svc_res = await client.post(
        f"/api/v1/organizations/{org_a}/company-dna/services",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "category": "Campus ERP",
            "description": "End-to-end university ERP & student lifecycle platform",
            "experience_years": 5,
            "evidence_status": "verified",
        },
    )
    assert svc_res.status_code == 201
    assert svc_res.json()["evidence_status"] == "verified"

    # 6. Add 3 Financial Years & check average turnover
    for fy, turnover in [
        ("2023-24", "4500000.00"),
        ("2024-25", "6000000.00"),
        ("2025-26", "7500000.00"),
    ]:
        fin_res = await client.post(
            f"/api/v1/organizations/{org_a}/company-dna/financials",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "financial_year": fy,
                "annual_turnover_inr": turnover,
                "audited_statement_available": True,
                "evidence_status": "verified",
            },
        )
        assert fin_res.status_code == 201

    # Duplicate financial year returns 409
    dup_fin = await client.post(
        f"/api/v1/organizations/{org_a}/company-dna/financials",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"financial_year": "2025-26", "annual_turnover_inr": "1000000.00"},
    )
    assert dup_fin.status_code == 409

    # 7. Add Project Experience (self_declared default)
    proj_res = await client.post(
        f"/api/v1/organizations/{org_a}/company-dna/projects",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "title": "State University Examination & ERP Portal",
            "client_name": "Telangana State Council of Higher Education",
            "client_category": "government",
            "contract_value_inr": "4200000.00",
            "duration_months": 18,
            "technologies_used": "Python, PostgreSQL, Next.js",
            "completion_status": "completed",
            "has_work_order": True,
            "has_completion_certificate": True,
        },
    )
    assert proj_res.status_code == 201
    assert proj_res.json()["evidence_status"] == "self_declared"

    # 8. Add Certification
    cert_res = await client.post(
        f"/api/v1/organizations/{org_a}/company-dna/certifications",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "certification_type": "ISO 27001",
            "issuer": "BSI",
            "certificate_number": "IS-27001-9988",
            "evidence_status": "verified",
        },
    )
    assert cert_res.status_code == 201

    # 9. Verify full Company DNA summary calculations
    dna_res = await client.get(
        f"/api/v1/organizations/{org_a}/company-dna",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert dna_res.status_code == 200
    dna = dna_res.json()
    assert dna["summary"]["completeness_percent"] == 100
    assert dna["summary"]["average_annual_turnover_inr"] == "6000000.00"
    assert dna["summary"]["turnover_years_count"] == 3
    assert dna["summary"]["verified_items_count"] == 5
    assert dna["summary"]["self_declared_items_count"] == 1

    # 10. RBAC: Viewer can read Company DNA, cannot write
    assert (
        await client.get(
            f"/api/v1/organizations/{org_a}/company-dna",
            headers={"Authorization": f"Bearer {token_v}"},
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/v1/organizations/{org_a}/company-dna/services",
            headers={"Authorization": f"Bearer {token_v}"},
            json={"category": "LMS"},
        )
    ).status_code == 403

    # 11. Tenant isolation: Org B owner cannot read or write Org A's Company DNA
    assert (
        await client.get(
            f"/api/v1/organizations/{org_a}/company-dna",
            headers={"Authorization": f"Bearer {token_b}"},
        )
    ).status_code == 403
    assert (
        await client.put(
            f"/api/v1/organizations/{org_a}/company-dna/profile",
            headers={"Authorization": f"Bearer {token_b}"},
            json={"registered_name": "Hijacked"},
        )
    ).status_code == 403
