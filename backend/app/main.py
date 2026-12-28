"""FastAPI entry point with rate limiting, CORS, security headers, logging, and error handling."""

from contextlib import asynccontextmanager
import uuid

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1 import analytics, auth, compare, health, location, monetization, providers, smart, users
from app.config import get_settings
from app.core.logging_utils import configure_logging
from app.core.rate_limit import limiter
from app.db.session import ensure_db_initialized

settings = get_settings()
logger = configure_logging(settings.debug)


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_db_initialized()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="FARE — Multi-Platform Ride Comparison API",
        version="1.0.0",
        description="Shared backend for FARE Web, Android, and iOS ride comparison platform (Mumbai Launch).",
        lifespan=lifespan,
    )

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
        error_id = uuid.uuid4().hex[:10]
        logger.error("Database error [%s] on %s %s: %s", error_id, request.method, request.url.path, type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Database service temporarily unavailable.", "error_id": error_id},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        error_id = uuid.uuid4().hex[:10]
        logger.exception("Unhandled server exception [%s] on %s %s", error_id, request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error. Please retry shortly.", "error_id": error_id},
        )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Platform"],
    )

    @app.middleware("http")
    async def security_headers_middleware(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(self)"
        return response

    @app.get("/")
    def root() -> dict:
        return {
            "name": settings.app_name,
            "tagline": "Enter Once. Compare Everything. Choose Smarter.",
            "docs_url": "/docs",
            "api_prefix": settings.api_prefix,
        }

    prefix = settings.api_prefix
    app.include_router(health.router, prefix=prefix)
    app.include_router(auth.router, prefix=prefix)
    app.include_router(users.router, prefix=prefix)
    app.include_router(location.router, prefix=prefix)
    app.include_router(compare.router, prefix=prefix)
    app.include_router(providers.router, prefix=prefix)
    app.include_router(smart.router, prefix=prefix)
    app.include_router(monetization.router, prefix=prefix)
    app.include_router(analytics.router, prefix=prefix)

    return app


app = create_app()
