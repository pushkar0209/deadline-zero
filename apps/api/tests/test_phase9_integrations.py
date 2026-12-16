import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.db.session import engine
from app.main import app
from app.models.student_platform import OpportunitySource
from app.services.opportunity_ingestion import (
    parse_html_jsonld,
    parse_json_feed,
    parse_rss_or_atom,
)


def test_ingestion_parsers_rss_json_and_jsonld():
    src = OpportunitySource(
        name="IIT Career Feed",
        source_type="rss",
        base_url="https://careers.example.edu.in",
        is_official=True,
    )
    rss_xml = """<?xml version="1.0"?>
    <rss version="2.0"><channel>
      <item>
        <title>Summer Research Intern 2027</title>
        <link>/internships/summer-2027</link>
        <description>Open for B.Tech CSE &amp; AI students.</description>
        <guid>rss-1</guid>
      </item>
    </channel></rss>"""
    rss_items = parse_rss_or_atom(rss_xml, src)
    assert len(rss_items) == 1
    assert rss_items[0]["title"] == "Summer Research Intern 2027"
    assert rss_items[0]["official_apply_url"] == "https://careers.example.edu.in/internships/summer-2027"

    json_payload = """{
      "opportunities": [
        {
          "id": "j-1",
          "title": "ML Engineer Intern",
          "organization": "DeepTech Labs",
          "category": "internships",
          "url": "/apply/ml-intern",
          "work_mode": "remote",
          "skills": ["Python", "PyTorch"]
        }
      ]
    }"""
    json_items = parse_json_feed(json_payload, src)
    assert len(json_items) == 1
    assert json_items[0]["skills"] == ["Python", "PyTorch"]
    assert json_items[0]["work_mode"] == "remote"

    html_doc = """
    <html><head>
      <script type="application/ld+json">
        {"@type": "JobPosting", "title": "Cloud Intern", "url": "/cloud", "hiringOrganization": {"name": "CloudCorp"}}
      </script>
    </head></html>
    """
    html_items = parse_html_jsonld(html_doc, src)
    assert len(html_items) == 1
    assert html_items[0]["issuing_authority"] == "CloudCorp"


@pytest.mark.asyncio
async def test_admin_bootstrap_ingestion_sync_and_llm_integration(monkeypatch):
    run_tag = uuid.uuid4().hex[:8]
    admin_email = f"admin_phase9_{run_tag}@example.com"
    monkeypatch.setattr(settings, "admin_emails", [admin_email])
    await engine.dispose()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": admin_email,
                "full_name": "Platform Admin",
                "password": "AdminPassword123!",
            },
        )
        assert reg.status_code == 201, reg.text
        assert reg.json()["user"]["role"] == "admin"
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        src_res = await client.post(
            "/api/v1/admin/sources",
            headers=headers,
            json={
                "name": "National Innovation Feed",
                "source_type": "json_feed",
                "base_url": "https://opportunities.example.in",
                "feed_url": "https://opportunities.example.in/feed.json",
                "is_official": True,
            },
        )
        assert src_res.status_code == 201, src_res.text
        source_id = src_res.json()["id"]

        future_deadline = (datetime.now(UTC) + timedelta(days=14)).isoformat()
        past_deadline = (datetime.now(UTC) - timedelta(days=2)).isoformat()
        fake_feed = f"""{{
          "items": [
            {{
              "id": "feed-active-{run_tag}",
              "title": "Backend Systems Intern {run_tag}",
              "organization": "FinStack India",
              "category": "internships",
              "url": "/jobs/backend-intern-{run_tag}",
              "work_mode": "hybrid",
              "deadline": "{future_deadline}",
              "skills": ["Python", "FastAPI"]
            }},
            {{
              "id": "feed-expired-{run_tag}",
              "title": "Closed Hackathon 2025 {run_tag}",
              "organization": "OldTech",
              "category": "hackathons",
              "url": "/hackathons/old-{run_tag}",
              "deadline": "{past_deadline}"
            }}
          ]
        }}"""

        class _FakeResp:
            status_code = 200
            text = fake_feed

            def raise_for_status(self):
                return None

        with (
            patch("app.services.opportunity_ingestion.check_robots_allowed", new=AsyncMock(return_value=True)),
            patch("app.services.opportunity_ingestion.httpx.AsyncClient.get", new=AsyncMock(return_value=_FakeResp())),
        ):
            sync_res = await client.post(f"/api/v1/admin/sources/{source_id}/sync", headers=headers)
        assert sync_res.status_code == 200, sync_res.text
        sync_body = sync_res.json()
        assert sync_body["status"] == "completed"
        assert sync_body["fetched_count"] == 2
        assert sync_body["created_count"] == 2

        runs_res = await client.get("/api/v1/admin/ingestion-runs", headers=headers)
        assert runs_res.status_code == 200
        assert len(runs_res.json()) >= 1

        exp_res = await client.post("/api/v1/admin/expire-opportunities", headers=headers)
        assert exp_res.status_code == 200

        # Verify AI assistant grounded call with mocked LLM response
        with (
            patch("app.services.ai_assistant.is_llm_configured", return_value=True),
            patch(
                "app.services.ai_assistant.generate_llm_text",
                new=AsyncMock(return_value="Based on your profile, Backend Systems Intern at FinStack India matches Python & FastAPI."),
            ),
        ):
            ask_res = await client.post(
                "/api/v1/student/assistant/ask",
                headers=headers,
                json={"question": "Which internships match my profile?"},
            )
        assert ask_res.status_code == 200, ask_res.text
        assert "FinStack India" in ask_res.json()["answer"]
        assert len(ask_res.json()["source_links"]) >= 1
