"""Health and system status endpoints."""

from fastapi import APIRouter

from app.config import get_settings
from app.services.cache import get_cache

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check() -> dict:
    settings = get_settings()
    cache = get_cache()
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.app_env,
        "cache_backend": cache.backend_name,
        "launch_market": "Mumbai, India",
    }
