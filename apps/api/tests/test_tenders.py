import uuid

import pymupdf
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.db.session import engine
from app.main import app


def unique_email(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}@example.in"


def build_text_tender_pdf() -> bytes:
    doc = pymupdf.open()
    page1 = doc.new_page()
    page1.insert_text(
        (50, 72),
        (
            "Tender ID: TG/EDU/2026/089\n"
            "Issuing Authority: Telangana State Council of Higher Education\n"
            "Scope of Work: Design and deployment of Campus ERP and LMS across 12 colleges.\n"
            "Submission Deadline: 15 Dec 2026 17:00 IST"
        ),
    )
    page2 = doc.new_page()
    page2.insert_text(
        (50, 72),
        (
            "Minimum average annual turnover of Rs. 50 Lakh over previous 3 financial years.\n"
            "Similar Project Experience: Completed at least 2 Campus ERP projects in universities.\n"
            "Mandatory Certifications: ISO 27001 and valid GST registration required.\n"
            "Earnest Money Deposit (EMD): Rs. 1,00,000 via online payment."
        ),
    )
    return doc.tobytes()


def build_scanned_blank_pdf() -> bytes:
    doc = pymupdf.open()
    doc.new_page()
    return doc.tobytes()


@pytest_asyncio.fixture
async def client():
    await engine.dispose()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client
    await engine.dispose()


@pytest.mark.asyncio
async def test_tender_pdf_extraction_ocr_detection_and_isolation(client: AsyncClient) -> None:
    password = "StrongPassword!2026"
    res_a = await client.post(
        "/api/v1/auth/register",
        json={
            "email": unique_email("tender-a"),
            "full_name": "Tender Manager A",
            "password": password,
            "organization_name": "Org A Tech",
        },
    )
    assert res_a.status_code == 201
    token_a = res_a.json()["access_token"]
    org_a = res_a.json()["memberships"][0]["organization_id"]

    res_b = await client.post(
        "/api/v1/auth/register",
        json={
            "email": unique_email("tender-b"),
            "full_name": "Tender Manager B",
            "password": password,
            "organization_name": "Org B Tech",
        },
    )
    assert res_b.status_code == 201
    token_b = res_b.json()["access_token"]

    # 1. Reject non-PDF file
    bad_upload = await client.post(
        f"/api/v1/organizations/{org_a}/tenders",
        headers={"Authorization": f"Bearer {token_a}"},
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert bad_upload.status_code == 400

    # 2. Upload multi-page text tender PDF
    pdf_bytes = build_text_tender_pdf()
    upload_res = await client.post(
        f"/api/v1/organizations/{org_a}/tenders",
        headers={"Authorization": f"Bearer {token_a}"},
        data={
            "title": "TSCHE Campus ERP & LMS Tender",
            "original_source_url": "https://tender.telangana.gov.in/example",
        },
        files={"file": ("tsche_erp_tender.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload_res.status_code == 201, upload_res.text
    tender = upload_res.json()
    tender_id = tender["id"]
    assert tender["page_count"] == 2
    assert tender["ocr_required"] is False
    assert tender["extraction_status"] == "extracted"
    assert len(tender["pages"]) == 2
    assert len(tender["requirements"]) >= 5

    categories = {r["category"] for r in tender["requirements"]}
    assert "financial" in categories
    assert "deadline" in categories
    assert "certification" in categories
    assert "emd" in categories

    # Every extracted requirement retains page_number and source_excerpt
    for req in tender["requirements"]:
        assert req["page_number"] in (1, 2)
        assert len(req["source_excerpt"]) > 0
        assert req["review_status"] == "pending_review"

    # 3. Confirm a requirement
    first_req_id = tender["requirements"][0]["id"]
    review_res = await client.patch(
        f"/api/v1/organizations/{org_a}/tenders/{tender_id}/requirements/{first_req_id}",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"review_status": "confirmed"},
    )
    assert review_res.status_code == 200
    assert review_res.json()["review_status"] == "confirmed"

    # 4. Download original immutable PDF
    dl_res = await client.get(
        f"/api/v1/organizations/{org_a}/tenders/{tender_id}/download",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert dl_res.status_code == 200
    assert dl_res.content == pdf_bytes

    # 5. Upload scanned/empty-text PDF -> flagged for OCR with zero invented requirements
    scanned_res = await client.post(
        f"/api/v1/organizations/{org_a}/tenders",
        headers={"Authorization": f"Bearer {token_a}"},
        files={"file": ("scanned_tender.pdf", build_scanned_blank_pdf(), "application/pdf")},
    )
    assert scanned_res.status_code == 201
    scanned = scanned_res.json()
    assert scanned["ocr_required"] is True
    assert scanned["extraction_status"] == "ocr_required"
    assert scanned["requirements"] == []

    # 6. Tenant isolation: Org B cannot access Org A's tender
    assert (
        await client.get(
            f"/api/v1/organizations/{org_a}/tenders",
            headers={"Authorization": f"Bearer {token_b}"},
        )
    ).status_code == 403
    assert (
        await client.get(
            f"/api/v1/organizations/{org_a}/tenders/{tender_id}",
            headers={"Authorization": f"Bearer {token_b}"},
        )
    ).status_code == 403
    assert (
        await client.get(
            f"/api/v1/organizations/{org_a}/tenders/{tender_id}/download",
            headers={"Authorization": f"Bearer {token_b}"},
        )
    ).status_code == 403
