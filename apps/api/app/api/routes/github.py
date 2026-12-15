import uuid
from datetime import UTC, datetime, timedelta

import httpx
import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.crypto import encrypt_secret
from app.db.session import get_db_session
from app.models.integrations import GitHubConnection, GitHubRepository, GitHubSkillEvidence
from app.models.user import User
from app.services.audit import record_audit_log
from app.services.github_integration import (
    build_github_authorize_url,
    exchange_github_code,
    is_github_oauth_configured,
    sync_github_profile_and_repos,
)

router = APIRouter(prefix="/integrations/github", tags=["github"])


class PortfolioSummaryUpdate(BaseModel):
    portfolio_summary: str = Field(min_length=5, max_length=2000)
    is_published_to_portfolio: bool = False


@router.get("/status")
async def github_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    conn = (
        await db.execute(select(GitHubConnection).where(GitHubConnection.user_id == current_user.id))
    ).scalar_one_or_none()
    repos = (
        await db.execute(
            select(GitHubRepository)
            .where(GitHubRepository.user_id == current_user.id)
            .order_by(GitHubRepository.stars_count.desc())
        )
    ).scalars().all()
    skills = (
        await db.execute(select(GitHubSkillEvidence).where(GitHubSkillEvidence.user_id == current_user.id))
    ).scalars().all()
    return {
        "oauth_configured": is_github_oauth_configured(),
        "connected": conn is not None,
        "github_username": conn.github_username if conn else None,
        "profile_url": conn.profile_url if conn else None,
        "public_repos_count": conn.public_repos_count if conn else 0,
        "followers_count": conn.followers_count if conn else 0,
        "last_synced_at": conn.last_synced_at.isoformat() if conn and conn.last_synced_at else None,
        "repositories": [
            {
                "id": str(r.id),
                "name": r.name,
                "repo_full_name": r.repo_full_name,
                "html_url": r.html_url,
                "description": r.description,
                "primary_language": r.primary_language,
                "topics": r.topics,
                "stars_count": r.stars_count,
                "forks_count": r.forks_count,
                "portfolio_summary": r.portfolio_summary,
                "is_published_to_portfolio": r.is_published_to_portfolio,
            }
            for r in repos
        ],
        "inferred_skills": [
            {
                "skill_name": s.skill_name,
                "evidence_type": s.evidence_type,
                "repo_count": s.repo_count,
                "sample_repos": s.sample_repos,
                "confidence_note": s.confidence_note,
            }
            for s in skills
        ],
    }


@router.get("/connect-url")
async def github_connect_url(current_user: User = Depends(get_current_user)) -> dict:
    if not is_github_oauth_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="GitHub OAuth credentials are not configured on the server.",
        )
    state = jwt.encode(
        {"sub": str(current_user.id), "exp": datetime.now(UTC) + timedelta(minutes=10)},
        settings.secret_key,
        algorithm=settings.jwt_algorithm,
    )
    return {"authorize_url": build_github_authorize_url(state)}


@router.get("/callback")
async def github_oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_db_session),
):
    try:
        decoded = jwt.decode(state, settings.secret_key, algorithms=[settings.jwt_algorithm])
        user_id = uuid.UUID(decoded["sub"])
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid OAuth state") from exc

    access_token = await exchange_github_code(code)
    async with httpx.AsyncClient(timeout=10.0) as client:
        user_resp = await client.get(
            "https://api.github.com/user",
            headers={"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github+json"},
        )
        user_resp.raise_for_status()
        gh_user = user_resp.json()

    conn = (
        await db.execute(select(GitHubConnection).where(GitHubConnection.user_id == user_id))
    ).scalar_one_or_none()
    if conn is None:
        conn = GitHubConnection(
            user_id=user_id,
            github_username=gh_user["login"],
            profile_url=gh_user["html_url"],
            avatar_url=gh_user.get("avatar_url"),
            encrypted_access_token=encrypt_secret(access_token),
        )
        db.add(conn)
    else:
        conn.github_username = gh_user["login"]
        conn.profile_url = gh_user["html_url"]
        conn.encrypted_access_token = encrypt_secret(access_token)

    await db.commit()
    await sync_github_profile_and_repos(db, conn)
    await record_audit_log(db, action="github.connected", actor_user_id=user_id, target_type="github_connection", target_id=str(user_id))
    await db.commit()
    return RedirectResponse(url=f"{settings.frontend_base_url.rstrip('/')}/connected-accounts?github=connected")


@router.post("/sync")
async def sync_github_now(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    conn = (
        await db.execute(select(GitHubConnection).where(GitHubConnection.user_id == current_user.id))
    ).scalar_one_or_none()
    if conn is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Connect GitHub first")
    repos_count, skills_count = await sync_github_profile_and_repos(db, conn)
    return {"repositories_synced": repos_count, "skills_inferred": skills_count}


@router.patch("/repositories/{repo_id}/portfolio")
async def update_repository_portfolio(
    repo_id: uuid.UUID,
    payload: PortfolioSummaryUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    repo = (
        await db.execute(
            select(GitHubRepository).where(
                GitHubRepository.id == repo_id, GitHubRepository.user_id == current_user.id
            )
        )
    ).scalar_one_or_none()
    if repo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Repository not found")
    repo.portfolio_summary = payload.portfolio_summary.strip()
    repo.is_published_to_portfolio = payload.is_published_to_portfolio
    await db.commit()
    return {
        "id": str(repo.id),
        "portfolio_summary": repo.portfolio_summary,
        "is_published_to_portfolio": repo.is_published_to_portfolio,
    }


@router.delete("/disconnect", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect_github(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    conn = (
        await db.execute(select(GitHubConnection).where(GitHubConnection.user_id == current_user.id))
    ).scalar_one_or_none()
    if conn is not None:
        await db.delete(conn)
        await record_audit_log(db, action="github.disconnected", actor_user_id=current_user.id, target_type="github_connection", target_id=str(current_user.id))
        await db.commit()
