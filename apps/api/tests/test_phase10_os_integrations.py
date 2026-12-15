import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.crypto import decrypt_secret, encrypt_secret
from app.main import app
from app.models.student_platform import OpportunitySource
from app.services.opportunity_ingestion import parse_arbeitnow_api, parse_remotive_api


def test_crypto_roundtrip_and_public_api_parsers():
    secret = "gho_test_token_12345"
    enc = encrypt_secret(secret)
    assert enc != secret
    assert decrypt_secret(enc) == secret

    src = OpportunitySource(name="Public Feed", source_type="remotive_api", base_url="https://remotive.com")
    remotive_json = '{"jobs":[{"id":1,"title":"Software Engineering Intern","company_name":"Acme","url":"https://remotive.com/1","tags":["Python","React"],"description":"Build Python APIs"}]}'
    r_items = parse_remotive_api(remotive_json, src)
    assert len(r_items) == 1
    assert r_items[0]["category"] == "internships"
    assert "Python" in r_items[0]["skills"]

    arbeit_json = '{"data":[{"slug":"ml-1","title":"Junior ML Engineer","company_name":"BetaAI","url":"https://arbeitnow.com/1","remote":true,"tags":["PyTorch"],"description":"PyTorch models"}]}'
    a_items = parse_arbeitnow_api(arbeit_json, src)
    assert len(a_items) == 1
    assert a_items[0]["work_mode"] == "remote"


@pytest.mark.asyncio
async def test_os_modules_notifications_oauth_career_collab_college_and_autopilot():
    suffix = uuid.uuid4().hex[:8]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        s1 = await client.post(
            "/api/v1/auth/register",
            json={"email": f"os_student1_{suffix}@example.com", "full_name": "Student One", "password": "Password123!"},
        )
        s2 = await client.post(
            "/api/v1/auth/register",
            json={"email": f"os_student2_{suffix}@example.com", "full_name": "Student Two", "password": "Password123!"},
        )
        assert s1.status_code == 201
        assert s2.status_code == 201
        h1 = {"Authorization": f"Bearer {s1.json()['access_token']}"}
        h2 = {"Authorization": f"Bearer {s2.json()['access_token']}"}
        s2_id = s2.json()["user"]["id"]

        # 1. Live stats
        stats = await client.get("/api/v1/opportunities/live-stats")
        assert stats.status_code == 200
        assert "total_live" in stats.json()

        # 2. Smart Notification Preferences
        pref_put = await client.put(
            "/api/v1/student/notifications/preferences",
            headers=h1,
            json={"email_enabled": True, "reminder_days": [7, 3, 1, 0], "min_match_score": 60},
        )
        assert pref_put.status_code == 200
        assert pref_put.json()["min_match_score"] == 60

        # 3. Google Calendar & GitHub status endpoints (unconfigured gracefully)
        g_stat = await client.get("/api/v1/integrations/google/status", headers=h1)
        gh_stat = await client.get("/api/v1/integrations/github/status", headers=h1)
        assert g_stat.status_code == 200 and g_stat.json()["connected"] is False
        assert gh_stat.status_code == 200 and gh_stat.json()["connected"] is False

        # 4. Career Intelligence: Skill Gap, Roadmap, Interview Prep
        gap = await client.post("/api/v1/student/career/skill-gap", headers=h1, json={"target_role": "AI/ML Engineer"})
        assert gap.status_code == 201
        assert "missing_skills" in gap.json()

        rm = await client.post(
            "/api/v1/student/career/roadmap",
            headers=h1,
            json={"target_role": "AI/ML Engineer", "weekly_hours": 12, "duration_weeks": 4},
        )
        assert rm.status_code == 201
        assert len(rm.json()["weeks"]) == 4

        iv = await client.post(
            "/api/v1/student/career/interview/start",
            headers=h1,
            json={"target_role": "AI/ML Engineer", "session_type": "technical"},
        )
        assert iv.status_code == 201
        sub = await client.post(
            f"/api/v1/student/career/interview/{iv.json()['id']}/submit",
            headers=h1,
            json={"answers": [{"id": 1, "answer": "Built a FastAPI + PyTorch inference service reducing p95 latency by 40%."}]},
        )
        assert sub.status_code == 200

        # 5. Collaboration: Visibility, Teammate Discovery, Team + Invite + Task
        await client.put(
            "/api/v1/student/collaboration/visibility",
            headers=h2,
            json={"is_discoverable": True, "looking_for_team": True, "preferred_roles": ["Backend"]},
        )
        mates = await client.get("/api/v1/student/collaboration/teammates", headers=h1)
        assert mates.status_code == 200
        assert any(m["user_id"] == s2_id for m in mates.json())

        team = await client.post("/api/v1/student/teams", headers=h1, json={"name": "ZeroHackers", "max_members": 4})
        assert team.status_code == 201
        team_id = team.json()["id"]
        inv = await client.post(
            "/api/v1/student/collaboration/invitations",
            headers=h1,
            json={"team_id": team_id, "invitee_user_id": s2_id, "role": "ML Lead"},
        )
        assert inv.status_code == 201
        acc = await client.patch(f"/api/v1/student/collaboration/invitations/{inv.json()['id']}?decision=accepted", headers=h2)
        assert acc.status_code == 200 and acc.json()["status"] == "accepted"

        # 6. College Intelligence
        inst = await client.post(
            "/api/v1/college/institutions",
            headers=h1,
            json={"name": "IIT Demo", "code": f"IIT{suffix.upper()}", "departments": ["CSE", "ECE"]},
        )
        assert inst.status_code == 201
        col_dash = await client.get("/api/v1/college/dashboard", headers=h1)
        assert col_dash.status_code == 200
        assert "aggregated_metrics" in col_dash.json()

        # 7. Autopilot
        ap_run = await client.post("/api/v1/student/autopilot/run", headers=h1)
        assert ap_run.status_code == 200
        assert ap_run.json()["status"] == "completed"
