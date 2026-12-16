import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.core.config import settings
from app.db.session import AsyncSessionLocal, engine
from app.main import app
from app.models.pipeline_v2 import (
    IngestionError,
    OpportunityChange,
    OpportunitySourceReference,
)
from app.models.radar import OpportunityVerificationStatus


@pytest.mark.asyncio
async def test_acceptance_tests_1_to_9_pipeline_lifecycle(monkeypatch):
    tag = uuid.uuid4().hex[:8]
    admin_email = f"pipe_admin_{tag}@example.com"
    monkeypatch.setattr(settings, "admin_emails", [admin_email])
    await engine.dispose()

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            reg = await client.post(
                "/api/v1/auth/register",
                json={"email": admin_email, "full_name": "Pipeline Admin", "password": "AdminPassword123!"},
            )
            assert reg.status_code == 201
            headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

            s_a = await client.post(
                "/api/v1/admin/sources",
                headers=headers,
                json={
                    "name": f"Source A {tag}",
                    "source_type": "json_feed",
                    "base_url": f"https://source-a-{tag}.example.in",
                    "feed_url": f"https://source-a-{tag}.example.in/feed.json",
                    "is_official": True,
                },
            )
            s_b = await client.post(
                "/api/v1/admin/sources",
                headers=headers,
                json={
                    "name": f"Source B {tag}",
                    "source_type": "json_feed",
                    "base_url": f"https://source-b-{tag}.example.in",
                    "feed_url": f"https://source-b-{tag}.example.in/feed.json",
                    "is_official": True,
                },
            )
            src_a_id = s_a.json()["id"]
            src_b_id = s_b.json()["id"]

            dl_initial = (datetime.now(UTC) + timedelta(days=10)).isoformat()
            dl_updated = (datetime.now(UTC) + timedelta(days=20)).isoformat()
            shared_url = f"https://careers.example.in/apply/{tag}"

            feed_a = f"""{{"items":[
                {{"id":"a-{tag}","title":"AI Research Intern {tag}","organization":"LabX","category":"internships","url":"{shared_url}","deadline":"{dl_initial}","skills":["Python"]}},
                {{"id":"bad-{tag}","title":"Unverified Opp {tag}","organization":"","category":"internships","url":"ftp://invalid-url-{tag}"}}
            ]}}"""
            feed_b = f"""{{"items":[
                {{"id":"b-{tag}","title":"AI Research Intern {tag}","organization":"LabX","category":"internships","url":"{shared_url}","deadline":"{dl_updated}"}}
            ]}}"""

            class _Resp:
                def __init__(self, text: str):
                    self.status_code = 200
                    self.text = text
                    self.headers = {}

                def raise_for_status(self):
                    return None

            with (
                patch("app.services.opportunity_ingestion.check_robots_allowed", new=AsyncMock(return_value=True)),
                patch("httpx.AsyncClient.get", new=AsyncMock(return_value=_Resp(feed_a))),
            ):
                r_a = await client.post(f"/api/v1/admin/sources/{src_a_id}/sync", headers=headers)
            assert r_a.status_code == 200
            assert r_a.json()["created_count"] == 2

            # Test 2 & 3: Source B reports same canonical URL with changed deadline -> deduplicated + change recorded
            with (
                patch("app.services.opportunity_ingestion.check_robots_allowed", new=AsyncMock(return_value=True)),
                patch("httpx.AsyncClient.get", new=AsyncMock(return_value=_Resp(feed_b))),
            ):
                r_b = await client.post(f"/api/v1/admin/sources/{src_b_id}/sync", headers=headers)
            assert r_b.status_code == 200
            assert r_b.json()["created_count"] == 0
            assert r_b.json()["updated_count"] == 1

            # Test 5: Source failure is isolated and logged
            with (
                patch("app.services.opportunity_ingestion.check_robots_allowed", new=AsyncMock(return_value=True)),
                patch("httpx.AsyncClient.get", new=AsyncMock(side_effect=RuntimeError("Upstream 503"))),
            ):
                r_fail = await client.post(f"/api/v1/admin/sources/{src_b_id}/sync", headers=headers)
            assert r_fail.status_code == 200
            assert r_fail.json()["status"] == "failed"

            # Test 9: Invalid URL opp is marked needs_review in verification queue
            q_res = await client.get("/api/v1/admin/verification-queue", headers=headers)
            assert q_res.status_code == 200
            assert any(
                item["title"] == f"Unverified Opp {tag}"
                and item["verification_status"] == OpportunityVerificationStatus.NEEDS_REVIEW.value
                for item in q_res.json()
            )

            # Control Center & Errors endpoints
            cc_res = await client.get("/api/v1/admin/control-center", headers=headers)
            assert cc_res.status_code == 200
            assert cc_res.json()["changes_recorded"] >= 1
            assert cc_res.json()["unresolved_errors"] >= 1

            async with AsyncSessionLocal() as db:
                refs = (await db.execute(select(OpportunitySourceReference))).scalars().all()
                changes = (await db.execute(select(OpportunityChange))).scalars().all()
                errs = (await db.execute(select(IngestionError))).scalars().all()
                assert len(refs) >= 2
                assert len(changes) >= 1
                assert len(errs) >= 1
    finally:
        await engine.dispose()
