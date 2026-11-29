from fastapi import APIRouter
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.db.session import AsyncSessionLocal

router = APIRouter(tags=["system"])


@router.get("/health", summary="API health check")
async def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "deadline-zero-api",
        "environment": settings.environment,
    }


@router.get("/health/ready", summary="API and database readiness check")
async def readiness_check() -> dict[str, str]:
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
        return {
            "status": "ok",
            "service": "deadline-zero-api",
            "database": "connected",
        }
    except (SQLAlchemyError, OSError) as exc:
        return {
            "status": "degraded",
            "service": "deadline-zero-api",
            "database": f"unavailable ({type(exc).__name__})",
        }
