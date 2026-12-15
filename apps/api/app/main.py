import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes.admin import router as admin_router
from app.api.routes.auth import router as auth_router
from app.api.routes.autopilot import router as autopilot_router
from app.api.routes.bids import router as bids_router
from app.api.routes.career_intelligence_v2 import router as career_intelligence_v2_router
from app.api.routes.career_tools import router as career_tools_router
from app.api.routes.collaboration import router as collaboration_router
from app.api.routes.college import router as college_router
from app.api.routes.company_dna import router as company_dna_router
from app.api.routes.dashboard import router as dashboard_router
from app.api.routes.github import router as github_router
from app.api.routes.google_calendar import router as google_calendar_router
from app.api.routes.health import router as health_router
from app.api.routes.intelligence import router as intelligence_router
from app.api.routes.notifications_v2 import router as notifications_v2_router
from app.api.routes.opportunities import router as opportunities_router
from app.api.routes.organizations import router as organizations_router
from app.api.routes.productivity import router as productivity_router
from app.api.routes.radar import router as radar_router
from app.api.routes.student import router as student_router
from app.api.routes.tenders import router as tenders_router
from app.api.routes.vault import router as vault_router
from app.core.config import settings
from app.services.redis_client import check_rate_limit
from app.services.scheduler import scheduler_loop

logging.basicConfig(
    level=logging.INFO if settings.environment == "production" else logging.DEBUG,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("deadline_zero")

show_docs = (
    settings.enable_api_docs
    if settings.enable_api_docs is not None
    else settings.environment != "production"
)

@asynccontextmanager
async def lifespan(_app: FastAPI):
    stop_event = asyncio.Event()
    task = None
    if settings.enable_background_scheduler and settings.environment != "test":
        task = asyncio.create_task(scheduler_loop(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task


app = FastAPI(
    title=settings.app_name,
    version="0.2.0",
    description="Never Miss an Opportunity. Never Miss a Deadline. AI-powered Student Opportunity & Career Intelligence Platform.",
    docs_url="/docs" if show_docs else None,
    redoc_url="/redoc" if show_docs else None,
    openapi_url="/openapi.json" if show_docs else None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    path = request.url.path
    if path.startswith(
        (f"{settings.api_v1_prefix}/auth/", f"{settings.api_v1_prefix}/student/assistant/")
    ):
        client_ip = request.client.host if request.client else "unknown"
        allowed = await check_rate_limit(
            f"rl:{client_ip}:{path}",
            limit=settings.rate_limit_requests_per_minute,
            window_seconds=60,
        )
        if not allowed:
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded. Please retry shortly."})
    return await call_next(request)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})

app.include_router(health_router, prefix=settings.api_v1_prefix)
app.include_router(auth_router, prefix=settings.api_v1_prefix)
app.include_router(organizations_router, prefix=settings.api_v1_prefix)
app.include_router(company_dna_router, prefix=settings.api_v1_prefix)
app.include_router(tenders_router, prefix=settings.api_v1_prefix)
app.include_router(intelligence_router, prefix=settings.api_v1_prefix)
app.include_router(vault_router, prefix=settings.api_v1_prefix)
app.include_router(radar_router, prefix=settings.api_v1_prefix)
app.include_router(bids_router, prefix=settings.api_v1_prefix)
app.include_router(dashboard_router, prefix=settings.api_v1_prefix)
app.include_router(student_router, prefix=settings.api_v1_prefix)
app.include_router(opportunities_router, prefix=settings.api_v1_prefix)
app.include_router(productivity_router, prefix=settings.api_v1_prefix)
app.include_router(career_tools_router, prefix=settings.api_v1_prefix)
app.include_router(admin_router, prefix=settings.api_v1_prefix)
app.include_router(notifications_v2_router, prefix=settings.api_v1_prefix)
app.include_router(google_calendar_router, prefix=settings.api_v1_prefix)
app.include_router(github_router, prefix=settings.api_v1_prefix)
app.include_router(career_intelligence_v2_router, prefix=settings.api_v1_prefix)
app.include_router(collaboration_router, prefix=settings.api_v1_prefix)
app.include_router(college_router, prefix=settings.api_v1_prefix)
app.include_router(autopilot_router, prefix=settings.api_v1_prefix)


@app.get("/", include_in_schema=False)
async def root() -> dict[str, str]:
    return {"name": "DEADLINE ZERO", "docs": "/docs", "health": f"{settings.api_v1_prefix}/health"}
