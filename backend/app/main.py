import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.errors import CorrelationIdMiddleware, register_error_handlers
from app.routers import (
    actions,
    analytics,
    audit,
    auth,
    incidents,
    investigations,
    knowledge,
    repositories,
    risk,
    webhooks,
)
from app.scheduler.jobs import start_scheduler, stop_scheduler

settings = get_settings()
logging.basicConfig(level=settings.log_level)
logger = logging.getLogger("releasops")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_integration_credentials()
    scheduler = start_scheduler()
    logger.info(
        "ReleaseOps backend starting (mock_github=%s mock_llm=%s mock_telegram=%s)",
        settings.use_mock_github(),
        settings.use_mock_llm(),
        settings.use_mock_telegram(),
    )
    yield
    stop_scheduler(scheduler)


app = FastAPI(title="ReleaseOps AI", lifespan=lifespan)

app.add_middleware(CorrelationIdMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
register_error_handlers(app)

app.include_router(auth.router)
app.include_router(webhooks.router)
app.include_router(repositories.router)
app.include_router(incidents.router)
app.include_router(investigations.router)
app.include_router(risk.router)
app.include_router(actions.router)
app.include_router(analytics.router)
app.include_router(knowledge.router)
app.include_router(audit.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
