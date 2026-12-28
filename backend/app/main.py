"""PDF Master Pro FastAPI application entry point."""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.config import get_settings
from app.database import SessionLocal, init_db
from app.jobs import cleanup_expired_jobs
from app.routers import ai, auth, convert, edit, files_preview, image, jobs, optimize, organize, security_ops
from app.schemas import HealthResponse
from app.services.utils import detect_capabilities

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("pdf_master_pro")
settings = get_settings()


async def _periodic_cleanup():
    while True:
        await asyncio.sleep(max(60, settings.cleanup_interval_minutes * 60))
        try:
            removed = cleanup_expired_jobs()
            if removed:
                logger.info("Cleaned up %d expired job(s).", removed)
        except Exception:
            logger.exception("Periodic cleanup error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    settings.storage_path.mkdir(parents=True, exist_ok=True)
    cleanup_task = asyncio.create_task(_periodic_cleanup())
    logger.info("%s v%s started (queue=%s, storage=%s)", settings.app_name, settings.app_version, "celery" if settings.use_celery else "threadpool", settings.storage_backend)
    yield
    cleanup_task.cancel()


app = FastAPI(
    title=f"{settings.app_name} API",
    version=settings.app_version,
    description=(
        "Production-ready backend API for PDF Master Pro: PDF organization, compression, "
        "conversion, editing, security, OCR, AI document intelligence, and image utilities."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


# Security headers middleware
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    # Allow same-origin embedding strictly for inline file previews
    if request.url.path.endswith("/preview"):
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
    else:
        response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(self), microphone=(), geolocation=()"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    return response


# Rate limiting via slowapi if available
try:
    from slowapi import Limiter, _rate_limit_exceeded_handler
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address

    limiter = Limiter(key_func=get_remote_address, default_limits=[settings.rate_limit_default])
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
except Exception:
    pass


# Consistent JSON error handler
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": str(exc.detail), "code": f"HTTP_{exc.status_code}"},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled server exception on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"error": "An internal server error occurred.", "code": "INTERNAL_ERROR"},
    )


# Register routers
app.include_router(auth.router)
app.include_router(jobs.router)
app.include_router(files_preview.router)
app.include_router(organize.router)
app.include_router(optimize.router)
app.include_router(convert.router)
app.include_router(edit.router)
app.include_router(security_ops.router)
app.include_router(ai.router)
app.include_router(image.router)


@app.get("/", tags=["Health"])
def root():
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health", response_model=HealthResponse, tags=["Health"])
def health_check():
    db_status = "ok"
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"

    return HealthResponse(
        status="healthy" if db_status == "ok" else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        database=db_status,
        storage=settings.storage_backend,
        queue="celery" if settings.use_celery else "threadpool",
        capabilities=detect_capabilities(),
    )


@app.get("/api/config/public", tags=["Health"])
def public_config():
    return {
        "max_upload_size_mb": settings.max_upload_size_mb,
        "max_files_per_job": settings.max_files_per_job,
        "file_retention_minutes": settings.file_retention_minutes,
        "ai_configured": bool(settings.ai_api_key),
        "capabilities": detect_capabilities(),
    }

