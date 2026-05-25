"""
AI-Assisted On-Screen Evaluation System
========================================
FastAPI Application Entry Point

Startup sequence:
1. Create DB tables (if not exist)
2. Seed demo data (if DB is empty)
3. Pre-warm embedding model (background)
4. Mount API router
"""
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.api import api_router
from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.db.init_db import create_tables, seed_data

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown events."""
    logger.info("═" * 60)
    logger.info(f"  {settings.app_name} v{settings.app_version} — Starting")
    logger.info("═" * 60)

    # ── Create upload directory ──────────────────────────────────────────────
    os.makedirs(settings.upload_dir, exist_ok=True)
    logger.info(f"Upload directory: {os.path.abspath(settings.upload_dir)}")

    # ── Init database ────────────────────────────────────────────────────────
    await create_tables()

    async with AsyncSessionLocal() as db:
        await seed_data(db)

    logger.info("Database ready.")
    logger.info("🚀 Server startup complete. Docs: http://localhost:8000/docs")
    logger.info("═" * 60)

    yield

    logger.info("Server shutting down.")


# ── App Instance ──────────────────────────────────────────────────────────────
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "AI-Assisted On-Screen Evaluation System. "
        "Evaluates subjective answers using Sentence-BERT semantic similarity "
        "with per-concept scoring, explainability, and human-in-the-loop review."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routes ────────────────────────────────────────────────────────────────────
app.include_router(api_router, prefix="/api/v1")


# ── Global Exception Handler ──────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.exception(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error. Please try again."},
    )


@app.get("/", tags=["Root"])
async def root():
    return {
        "app": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "api": "/api/v1",
    }
