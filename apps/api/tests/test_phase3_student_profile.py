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
async def test_student_onboarding_profile_skills_documents_and_isolation(client: AsyncClient) -> None:
    email_a = unique_email("student_a")
    email_b = unique_email("student_b")
    password = "StudentPass!2026"

    res_a = await client.post(
        "/api/v1/auth/register",
        json={"email": email_a, "full_name": "Rohan Rao", "password": password},
    )
    assert res_a.status_code == 201
    headers_a = {"Authorization": f"Bearer {res_a.json()['access_token']}"}

    res_b = await client.post(
        "/api/v1/auth/register",
        json={"email": email_b, "full_name": "Sneha Nair", "password": password},
    )
    assert res_b.status_code == 201
    headers_b = {"Authorization": f"Bearer {res_b.json()['access_token']}"}

    onboard_res = await client.post(
        "/api/v1/student/onboarding",
        headers=headers_a,
        json={
            "profile": {
                "headline": "Final Year B.Tech CSE AI & ML",
                "current_location": "Hyderabad, Telangana",
                "github_url": "https://github.com/rohanrao",
            },
            "academic": {
                "college_name": "CBIT Hyderabad",
                "university": "Osmania University",
                "degree": "B.Tech",
                "branch": "CSE AI & ML",
                "current_year": 4,
                "current_semester": 7,
                "graduation_year": 2027,
                "cgpa_or_percentage": 8.75,
            },
            "preferences": {
                "interests": ["AI and machine learning", "Software development"],
                "preferred_opportunity_types": ["Internship", "Hackathons"],
                "preferred_work_modes": ["remote", "hybrid"],
            },
            "skills": [
                {"name": "Python", "category": "language", "proficiency": "advanced"},
                {"name": "React", "category": "framework", "proficiency": "intermediate"},
                {"name": "PyTorch", "category": "aiml", "proficiency": "intermediate"},
            ],
        },
    )
    assert onboard_res.status_code == 200, onboard_res.text
    onboard_data = onboard_res.json()
    assert onboard_data["profile"]["onboarding_completed"] is True
    assert onboard_data["completeness_score"] == 90
    assert len(onboard_data["skills"]) == 3

    # Upload resume PDF -> completeness becomes 100
    up_res = await client.post(
        "/api/v1/student/documents",
        headers=headers_a,
        files={"file": ("resume.pdf", b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF", "application/pdf")},
        data={"title": "Rohan Resume 2026", "doc_type": "resume", "is_primary": "true"},
    )
    assert up_res.status_code == 201, up_res.text
    doc_id = up_res.json()["id"]

    prof_res = await client.get("/api/v1/student/profile", headers=headers_a)
    assert prof_res.status_code == 200
    assert prof_res.json()["completeness_score"] == 100
    assert prof_res.json()["missing_sections"] == []

    # Owner can download; another student is isolated (404)
    dl_a = await client.get(f"/api/v1/student/documents/{doc_id}/download", headers=headers_a)
    assert dl_a.status_code == 200
    dl_b = await client.get(f"/api/v1/student/documents/{doc_id}/download", headers=headers_b)
    assert dl_b.status_code == 404

    # Cleanup
    del_res = await client.delete(f"/api/v1/student/documents/{doc_id}", headers=headers_a)
    assert del_res.status_code == 204
