from datetime import UTC, datetime
from urllib.parse import urlencode

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.crypto import decrypt_secret
from app.models.integrations import GitHubConnection, GitHubRepository, GitHubSkillEvidence
from app.services.resume_intelligence import SKILL_LEXICON

GITHUB_AUTH_URL = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_API_BASE = "https://api.github.com"


def is_github_oauth_configured() -> bool:
    return bool(settings.github_client_id and settings.github_client_secret and settings.github_redirect_uri)


def build_github_authorize_url(state: str) -> str:
    params = {
        "client_id": settings.github_client_id or "",
        "redirect_uri": settings.github_redirect_uri or "",
        "scope": "read:user",
        "state": state,
    }
    return f"{GITHUB_AUTH_URL}?{urlencode(params)}"


async def exchange_github_code(code: str) -> str:
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            GITHUB_TOKEN_URL,
            headers={"Accept": "application/json"},
            data={
                "client_id": settings.github_client_id,
                "client_secret": settings.github_client_secret,
                "code": code,
                "redirect_uri": settings.github_redirect_uri,
            },
        )
        resp.raise_for_status()
        return resp.json()["access_token"]


async def sync_github_profile_and_repos(db: AsyncSession, conn: GitHubConnection) -> tuple[int, int]:
    token = decrypt_secret(conn.encrypted_access_token)
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    }
    async with httpx.AsyncClient(timeout=15.0) as client:
        user_resp = await client.get(f"{GITHUB_API_BASE}/user", headers=headers)
        user_resp.raise_for_status()
        user_data = user_resp.json()

        repos_resp = await client.get(
            f"{GITHUB_API_BASE}/user/repos",
            headers=headers,
            params={"visibility": "public", "sort": "updated", "per_page": 30},
        )
        repos_resp.raise_for_status()
        repos_data = repos_resp.json()

    now = datetime.now(UTC)
    conn.github_username = user_data.get("login") or conn.github_username
    conn.profile_url = user_data.get("html_url") or conn.profile_url
    conn.avatar_url = user_data.get("avatar_url")
    conn.public_repos_count = int(user_data.get("public_repos") or len(repos_data))
    conn.followers_count = int(user_data.get("followers") or 0)
    conn.last_synced_at = now

    skill_map: dict[str, list[str]] = {}
    repo_count = 0

    for row in repos_data:
        if row.get("private"):
            continue
        repo_count += 1
        full_name = row["full_name"]
        existing = (
            await db.execute(
                select(GitHubRepository).where(
                    GitHubRepository.user_id == conn.user_id,
                    GitHubRepository.repo_full_name == full_name,
                )
            )
        ).scalar_one_or_none()
        lang = row.get("language")
        topics = list(row.get("topics") or [])
        desc = row.get("description") or ""
        if existing is None:
            existing = GitHubRepository(
                user_id=conn.user_id,
                repo_full_name=full_name,
                name=row["name"],
                html_url=row["html_url"],
                description=desc,
                primary_language=lang,
                topics=topics,
                stars_count=int(row.get("stargazers_count") or 0),
                forks_count=int(row.get("forks_count") or 0),
                portfolio_summary=f"Built {row['name']} ({lang or 'Multi-language'}): {desc or 'Public project repository.'}",
                synced_at=now,
            )
            db.add(existing)
        else:
            existing.description = desc
            existing.primary_language = lang
            existing.topics = topics
            existing.stars_count = int(row.get("stargazers_count") or 0)
            existing.forks_count = int(row.get("forks_count") or 0)
            existing.synced_at = now

        haystack = f"{lang or ''} {' '.join(topics)} {desc}".lower()
        for sk in SKILL_LEXICON:
            if sk.lower() in haystack:
                skill_map.setdefault(sk, []).append(row["name"])

    for skill_name, repo_names in skill_map.items():
        ev = (
            await db.execute(
                select(GitHubSkillEvidence).where(
                    GitHubSkillEvidence.user_id == conn.user_id,
                    GitHubSkillEvidence.skill_name == skill_name,
                )
            )
        ).scalar_one_or_none()
        if ev is None:
            db.add(
                GitHubSkillEvidence(
                    user_id=conn.user_id,
                    skill_name=skill_name,
                    evidence_type="github_inferred",
                    repo_count=len(repo_names),
                    sample_repos=repo_names[:5],
                    confidence_note="Inferred from public GitHub repositories (does not prove mastery alone).",
                )
            )
        else:
            ev.repo_count = len(repo_names)
            ev.sample_repos = repo_names[:5]

    await db.commit()
    return repo_count, len(skill_map)
