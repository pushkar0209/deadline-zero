import uuid

import pymupdf
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.db.session import engine
from app.main import app


def unique_email(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}@example.in"


def build_eligibility_tender_pdf() -> bytes:
    doc = pymupdf.open()
    page1 = doc.new_page()
    page1.insert_text(
        (50, 72),
        (
            "Tender ID: TG/TECH/2026/301\n"
            "Issuing Authority: Telangana Higher Education Board, Hyderabad\n"
            "Scope of Work: Implementation of Campus ERP and LMS platform.\n"
            "Minimum average annual turnover of Rs. 50 Lakh over the previous 3 financial years.\n"
            "Similar Project Experience: Completed at least 2 Campus ERP projects in universities.\n"
            "Mandatory Certifications: ISO 27001 and GST registration required.\n"
            "Submission Deadline: 20 Dec 2026 17:00 IST"
        ),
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
async def test_eligibility_unknown_pass_fail_weights_and_isolation(client: AsyncClient) -> None:
    password = "StrongPassword!2026"
    res_a = await client.post(
        "/api/v1/auth/register",
        json={
            "email": unique_email("intel-a"),
            "full_name": "Founder A",
            "password": password,
            "organization_name": "Charminar Cloud Systems",
        },
    )
    assert res_a.status_code == 201
    token_a = res_a.json()["access_token"]
    org_a = res_a.json()["memberships"][0]["organization_id"]

    res_b = await client.post(
        "/api/v1/auth/register",
        json={
            "email": unique_email("intel-b"),
            "full_name": "Founder B",
            "password": password,
            "organization_name": "Other Org",
        },
    )
    assert res_b.status_code == 201
    token_b = res_b.json()["access_token"]

    # Populate Org A Company DNA with only 2 financial years (PRD example -> UNKNOWN)
    await client.put(
        f"/api/v1/organizations/{org_a}/company-dna/profile",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "registered_name": "Charminar Cloud Systems Pvt Ltd",
            "gstin": "36AABCC1234D1Z2",
            "registered_office": "Hyderabad, Telangana",
        },
    )
    await client.post(
        f"/api/v1/organizations/{org_a}/company-dna/services",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"category": "Campus ERP", "experience_years": 4, "evidence_status": "verified"},
    )
    for fy, amt in [("2023-24", "4500000.00"), ("2024-25", "6000000.00")]:
        await client.post(
            f"/api/v1/organizations/{org_a}/company-dna/financials",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "financial_year": fy,
                "annual_turnover_inr": amt,
                "audited_statement_available": True,
                "evidence_status": "verified",
            },
        )
    await client.post(
        f"/api/v1/organizations/{org_a}/company-dna/projects",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "title": "College ERP Rollout",
            "client_name": "Osmania Affiliate College",
            "client_category": "university",
            "completion_status": "completed",
            "has_work_order": True,
            "has_completion_certificate": True,
        },
    )

    # Upload tender PDF
    upload_res = await client.post(
        f"/api/v1/organizations/{org_a}/tenders",
        headers={"Authorization": f"Bearer {token_a}"},
        data={"title": "Telangana Campus ERP Tender"},
        files={"file": ("tender.pdf", build_eligibility_tender_pdf(), "application/pdf")},
    )
    assert upload_res.status_code == 201
    tender_id = upload_res.json()["id"]

    # 1. Run evaluation with only 2 financial years -> financial MUST be UNKNOWN
    eval1 = await client.post(
        f"/api/v1/organizations/{org_a}/tenders/{tender_id}/evaluate",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert eval1.status_code == 200, eval1.text
    report1 = eval1.json()
    assert "legally binding" in report1["disclaimer"].lower()
    fin_item1 = next(a for a in report1["assessments"] if a["category"] == "financial")
    assert fin_item1["status"] == "UNKNOWN"
    cert_item1 = next(a for a in report1["assessments"] if a["category"] == "certification")
    assert cert_item1["status"] == "UNKNOWN"
    exp_item1 = next(a for a in report1["assessments"] if a["category"] == "experience")
    assert exp_item1["status"] == "FAIL"

    # 2. Add 3rd financial year (75L -> 3-yr avg = 60L >= 50L) and ISO 27001 verified cert
    await client.post(
        f"/api/v1/organizations/{org_a}/company-dna/financials",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "financial_year": "2025-26",
            "annual_turnover_inr": "7500000.00",
            "audited_statement_available": True,
            "evidence_status": "verified",
        },
    )
    await client.post(
        f"/api/v1/organizations/{org_a}/company-dna/certifications",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "certification_type": "ISO 27001",
            "issuer": "BSI",
            "evidence_status": "verified",
        },
    )

    # Invalid weights summing != 100 rejected
    bad_weights = await client.post(
        f"/api/v1/organizations/{org_a}/tenders/{tender_id}/evaluate",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "weights": {
                "technical": 50,
                "experience": 25,
                "scope": 20,
                "financial": 15,
                "geographic": 10,
            }
        },
    )
    assert bad_weights.status_code == 422

    # Re-evaluate -> financial and certification become PASS
    eval2 = await client.post(
        f"/api/v1/organizations/{org_a}/tenders/{tender_id}/evaluate",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert eval2.status_code == 200
    report2 = eval2.json()
    fin_item2 = next(a for a in report2["assessments"] if a["category"] == "financial")
    assert fin_item2["status"] == "PASS"
    assert "6,000,000.00" in fin_item2["calculation_detail"]
    cert_item2 = next(a for a in report2["assessments"] if a["category"] == "certification")
    assert cert_item2["status"] == "PASS"

    # 3. Human review override on experience item
    exp_item2 = next(a for a in report2["assessments"] if a["category"] == "experience")
    review_res = await client.patch(
        f"/api/v1/organizations/{org_a}/tenders/{tender_id}/assessments/{exp_item2['id']}",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"human_status": "REVIEW", "human_notes": "Evaluating consortium partner project."},
    )
    assert review_res.status_code == 200
    assert review_res.json()["effective_status"] == "REVIEW"

    # 4. GET report returns updated human_status & counts
    get_report = await client.get(
        f"/api/v1/organizations/{org_a}/tenders/{tender_id}/report",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert get_report.status_code == 200
    assert get_report.json()["match"]["overall_score"] > 0

    # 5. Tenant isolation: Org B blocked
    assert (
        await client.get(
            f"/api/v1/organizations/{org_a}/tenders/{tender_id}/report",
            headers={"Authorization": f"Bearer {token_b}"},
        )
    ).status_code == 403
