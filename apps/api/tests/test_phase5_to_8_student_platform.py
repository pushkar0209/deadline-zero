import uuid
from datetime import UTC, datetime, timedelta

import pymupdf
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import update

from app.db.session import AsyncSessionLocal, engine
from app.main import app
from app.models.user import User, UserRole


@pytest_asyncio.fixture
async def client():
    await engine.dispose()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client
    await engine.dispose()


@pytest.mark.asyncio
async def test_phases_5_to_8_matching_tracker_resume_assistant_and_admin(client: AsyncClient) -> None:
    admin_email = f"admin.{uuid.uuid4().hex[:8]}@example.in"
    student_email = f"stud.{uuid.uuid4().hex[:8]}@example.in"
    teammate_email = f"mate.{uuid.uuid4().hex[:8]}@example.in"
    pwd = "StrongPassword!2026"

    reg_admin = await client.post(
        "/api/v1/auth/register",
        json={"email": admin_email, "full_name": "Platform Admin", "password": pwd},
    )
    assert reg_admin.status_code == 201
    admin_id = uuid.UUID(reg_admin.json()["user"]["id"])
    admin_headers = {"Authorization": f"Bearer {reg_admin.json()['access_token']}"}

    async with AsyncSessionLocal() as db:
        await db.execute(
            update(User).where(User.id == admin_id).values(role=UserRole.ADMIN.value)
        )
        await db.commit()

    reg_student = await client.post(
        "/api/v1/auth/register",
        json={"email": student_email, "full_name": "Meera Iyer", "password": pwd},
    )
    assert reg_student.status_code == 201
    student_headers = {"Authorization": f"Bearer {reg_student.json()['access_token']}"}

    reg_mate = await client.post(
        "/api/v1/auth/register",
        json={"email": teammate_email, "full_name": "Dev Joshi", "password": pwd},
    )
    assert reg_mate.status_code == 201

    # Student blocked from admin analytics
    forb = await client.get("/api/v1/admin/analytics", headers=student_headers)
    assert forb.status_code == 403

    # Admin creates verified internship
    deadline = (datetime.now(UTC) + timedelta(days=2)).isoformat()
    opp_res = await client.post(
        "/api/v1/admin/opportunities",
        headers=admin_headers,
        json={
            "external_reference": f"ADM-{uuid.uuid4().hex[:8]}",
            "title": "ML Research Intern",
            "category": "internships",
            "issuing_authority": "IIIT Hyderabad",
            "location": "Hyderabad",
            "work_mode": "hybrid",
            "original_url": "https://example.in/ml-intern",
            "official_apply_url": "https://example.in/ml-intern/apply",
            "submission_deadline": deadline,
            "stipend_min_inr": 30000,
            "verification_status": "verified",
            "summary": "Build Python and PyTorch NLP models.",
            "skills": [
                {"skill_name": "Python", "is_mandatory": True},
                {"skill_name": "PyTorch", "is_mandatory": True},
            ],
            "eligibility": {
                "eligible_degrees": ["B.Tech"],
                "eligible_branches": ["CSE"],
                "eligible_years": [3, 4],
                "min_cgpa": 8.0,
            },
        },
    )
    assert opp_res.status_code == 201, opp_res.text
    opp_id = opp_res.json()["id"]

    # Student completes onboarding
    onb = await client.post(
        "/api/v1/student/onboarding",
        headers=student_headers,
        json={
            "profile": {"headline": "CSE AI Student", "current_location": "Hyderabad"},
            "academic": {
                "college_name": "IIIT-H",
                "degree": "B.Tech",
                "branch": "CSE",
                "current_year": 4,
                "graduation_year": 2027,
                "cgpa_or_percentage": 8.9,
            },
            "preferences": {
                "interests": ["AI and machine learning"],
                "preferred_opportunity_types": ["Internship"],
                "preferred_work_modes": ["hybrid"],
            },
            "skills": [{"name": "Python", "category": "language", "proficiency": "advanced"}],
        },
    )
    assert onb.status_code == 200

    # Phase 5: Match evaluation
    match_res = await client.post(f"/api/v1/opportunities/{opp_id}/match", headers=student_headers)
    assert match_res.status_code == 200
    assert match_res.json()["eligibility_status"] == "likely_eligible"
    assert "PyTorch" in match_res.json()["missing_skills"]

    rec_res = await client.get("/api/v1/opportunities/recommended?limit=50", headers=student_headers)
    assert rec_res.status_code == 200
    assert any(r["opportunity"]["id"] == opp_id for r in rec_res.json())

    # Phase 6: Application tracker + calendar + reminders + teams
    app_res = await client.post(
        "/api/v1/student/applications",
        headers=student_headers,
        json={
            "opportunity_id": opp_id,
            "title": "ML Research Intern",
            "organization_name": "IIIT Hyderabad",
            "deadline_at": deadline,
            "status": "preparing",
        },
    )
    assert app_res.status_code == 201
    app_id = app_res.json()["id"]

    upd_res = await client.patch(
        f"/api/v1/student/applications/{app_id}",
        headers=student_headers,
        json={"status": "applied"},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["status"] == "applied"

    cal_res = await client.get("/api/v1/student/calendar", headers=student_headers)
    assert cal_res.status_code == 200
    assert any(ev["title"] == "ML Research Intern" for ev in cal_res.json())

    rem_res = await client.post(
        "/api/v1/student/notifications/generate-reminders", headers=student_headers
    )
    assert rem_res.status_code == 200
    assert rem_res.json()["reminders_created"] >= 1

    team_res = await client.post(
        "/api/v1/student/teams",
        headers=student_headers,
        json={"name": "AI Hackers", "project_idea": "Deadline Zero AI"},
    )
    assert team_res.status_code == 201
    team_id = team_res.json()["id"]
    mem_res = await client.post(
        f"/api/v1/student/teams/{team_id}/members",
        headers=student_headers,
        json={"email": teammate_email, "role": "ml_engineer"},
    )
    assert mem_res.status_code == 201

    # Phase 7: Resume Analyzer + AI Career Assistant
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        "Meera Iyer\nB.Tech CSE CGPA 8.9 IIIT Hyderabad\nSkills: Python, SQL, FastAPI, Docker\n"
        "Projects: Built an NLP search engine and deployed on cloud.\n"
        "Internship: Software Engineering Intern at TechCorp.\n"
        "Certifications: AWS Cloud Practitioner.",
    )
    pdf_bytes = doc.tobytes()
    doc.close()

    res_an = await client.post(
        "/api/v1/student/resume/analyze",
        headers=student_headers,
        files={"file": ("meera_resume.pdf", pdf_bytes, "application/pdf")},
        data={"target_opportunity_id": opp_id},
    )
    assert res_an.status_code == 201, res_an.text
    assert "PyTorch" in res_an.json()["missing_keywords"]
    assert res_an.json()["completeness_score"] >= 75

    ai_res = await client.post(
        "/api/v1/student/assistant/ask",
        headers=student_headers,
        json={"question": "Which internships match my profile?"},
    )
    assert ai_res.status_code == 200
    assert "ML Research Intern" in ai_res.json()["answer"]
    assert len(ai_res.json()["source_links"]) >= 1

    # Phase 8: Admin analytics
    an_res = await client.get("/api/v1/admin/analytics", headers=admin_headers)
    assert an_res.status_code == 200
    assert an_res.json()["verified_opportunities"] >= 1
