"""FastAPI application entrypoint.

Run: `uvicorn app.api.main:app --host 0.0.0.0 --port 8080`
Routers are included as phases land (stories in Phase 2, push in Phase 6).
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.logging import configure_logging

configure_logging()
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Living Stories API starting (env=%s)", settings.app_env)
    yield
    log.info("Living Stories API shutting down")


app = FastAPI(title="Living Stories API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["meta"])
async def health() -> dict[str, str]:
    return {"status": "ok", "env": settings.app_env}


# --- Routers (imported defensively so /health works at every phase boundary) ---
try:  # stories router lands in Phase 2
    from app.api.routers import stories

    app.include_router(stories.router)
except ImportError:
    log.info("stories router not present yet (pre-Phase 2)")

try:  # push + profile routers land in Phase 6
    from app.api.routers import push

    app.include_router(push.router)
except ImportError:
    log.info("push router not present yet (pre-Phase 6)")

try:
    from app.api.routers import profile

    app.include_router(profile.router)
except ImportError:
    log.info("profile router not present yet (pre-Phase 6)")
