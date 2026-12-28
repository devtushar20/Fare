"""FastAPI entry point with rate limiting, CORS, security headers, and versioned routers."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.api.v1 import analytics, auth, compare, health, location, monetization, providers, smart, users
from app.config import get_settings
from app.db.session import init_db

settings = get_settings()
limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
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
