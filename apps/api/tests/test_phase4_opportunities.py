import uuid
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.db.session import AsyncSessionLocal, engine
from app.main import app
from app.models.radar import Opportunity, OpportunityStatus, OpportunityVerificationStatus, WorkMode
from app.models.student_platform import OpportunityEligibility, OpportunitySkill


@pytest_asyncio.fixture
async def client():
    await engine.dispose()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client
    await engine.dispose()


@pytest.mark.asyncio
async def test_opportunity_categories_filtering_saving_and_details(client: AsyncClient) -> None:
    cat_res = await client.get("/api/v1/opportunities/categories")
    assert cat_res.status_code == 200
    assert len(cat_res.json()) == 17

    email = f"opp.{uuid.uuid4().hex[:8]}@example.in"
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Kiran Patel", "password": "StrongPass!2026"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    opp_id = uuid.uuid4()
    async with AsyncSessionLocal() as db:
        opp = Opportunity(
            id=opp_id,
            external_reference=f"INT-{uuid.uuid4().hex[:8]}",
            title="AI & ML Summer Internship",
            category="internships",
            issuing_authority="IIT Hyderabad AI Lab",
            location="Hyderabad",
            work_mode=WorkMode.HYBRID.value,
            original_url="https://example.in/ai-intern",
            official_apply_url="https://example.in/ai-intern/apply",
            submission_deadline=datetime.now(UTC) + timedelta(days=5),
            stipend_min_inr=25000,
            stipend_max_inr=35000,
            tender_status=OpportunityStatus.LIVE.value,
            verification_status=OpportunityVerificationStatus.VERIFIED.value,
            is_open_to_all=False,
            summary="Work on applied NLP and ML pipelines.",
        )
        db.add(opp)
        await db.flush()
        db.add(OpportunitySkill(opportunity_id=opp.id, skill_name="Python", is_mandatory=True))
        db.add(
            OpportunityEligibility(
                opportunity_id=opp.id,
                eligible_degrees=["B.Tech"],
                eligible_branches=["CSE", "CSE AI & ML"],
                eligible_years=[3, 4],
                min_cgpa=7.5,
            )
        )
        await db.commit()

    list_res = await client.get(
        "/api/v1/opportunities?category=internships&branch=CSE&year=4&paid_only=true&skill=Python",
        headers=headers,
    )
    assert list_res.status_code == 200
    items = list_res.json()
    assert any(item["id"] == str(opp_id) for item in items)

    save_res = await client.post(f"/api/v1/opportunities/{opp_id}/save", headers=headers)
    assert save_res.status_code == 201

    detail_res = await client.get(f"/api/v1/opportunities/{opp_id}", headers=headers)
    assert detail_res.status_code == 200
    assert detail_res.json()["is_saved"] is True
    assert detail_res.json()["verification_status"] == "verified"

    unsave_res = await client.delete(f"/api/v1/opportunities/{opp_id}/save", headers=headers)
    assert unsave_res.status_code == 204
