"""TechNova OS v1 — FastAPI application entry point.

Startup sequence:
  1. Load config and initialise the PostgreSQL connection pool
  2. Register all routers (auth, employees, assignments, companies, reports, memory, analytics, escalations)
  3. Mount the WebSocket progress endpoint
  4. Start the APScheduler weekly summary job

Run with:
    uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.auth.router import router as auth_router
from api.routers.employees import router as employees_router
from api.routers.assignments import router as assignments_router
from api.routers.companies import router as companies_router
from api.routers.reports import router as reports_router
from api.routers.memory import router as memory_router
from api.routers.analytics import router as analytics_router
from api.routers.escalations import router as escalations_router
from api.websocket.progress import router as ws_router
from api.scheduler.weekly import start_scheduler, stop_scheduler
from src.config import load_config
from src.memory.db import init_pool
from src.utils.logging import get_logger

log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI lifespan: initialise resources on startup, clean up on shutdown."""
    # Startup
    cfg = load_config()
    init_pool(cfg.postgres_dsn)
    log.info("PostgreSQL connection pool initialised")

    scheduler = start_scheduler()

    yield

    # Shutdown
    stop_scheduler()
    log.info("TechNova OS v1 API shutdown complete")


app = FastAPI(
    title="TechNova OS v1 API",
    description="REST + WebSocket API for operating BDS-001 and future Digital Employees.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — configurable for dashboard origin
_allow_origins_raw = os.environ.get("ALLOW_ORIGINS", "http://localhost:3000")
_allow_origins = [o.strip() for o in _allow_origins_raw.split(",")]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allow_origins,
    allow_credentials=True,  # Required for httpOnly cookie auth
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register all routers
app.include_router(auth_router)
app.include_router(employees_router)
app.include_router(assignments_router)
app.include_router(companies_router)
app.include_router(reports_router)
app.include_router(memory_router)
app.include_router(analytics_router)
app.include_router(escalations_router)
app.include_router(ws_router)


@app.get("/health")
def health():
    """Health check endpoint for Docker Compose and load balancers."""
    return {"status": "ok", "service": "technova-os-api", "version": "1.0.0"}
