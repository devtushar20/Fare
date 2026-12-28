"""Cache service backed by Redis with transparent in-memory TTL fallback."""

import json
import time
from threading import Lock
from typing import Any

from app.config import get_settings


class CacheService:
    """Thread-safe TTL cache supporting optional Redis backend."""

    def __init__(self, redis_url: str = "") -> None:
        self._memory: dict[str, tuple[float, str]] = {}
        self._lock = Lock()
        self._redis = None
        if redis_url:
            try:
                import redis  # type: ignore

                client = redis.Redis.from_url(redis_url, decode_responses=True, socket_timeout=1.5)
                client.ping()
                self._redis = client
            except Exception:
                self._redis = None

    @property
    def backend_name(self) -> str:
        return "redis" if self._redis is not None else "memory"

    def get_json(self, key: str) -> Any | None:
        if self._redis is not None:
            try:
                raw = self._redis.get(key)
                return json.loads(raw) if raw else None
            except Exception:
                pass
        with self._lock:
            item = self._memory.get(key)
            if not item:
                return None
            expires_at, raw = item
            if time.time() > expires_at:
                del self._memory[key]
                return None
            return json.loads(raw)

    def set_json(self, key: str, value: Any, ttl_seconds: int = 120) -> None:
        raw = json.dumps(value, default=str)
        if self._redis is not None:
            try:
                self._redis.setex(key, ttl_seconds, raw)
                return
            except Exception:
                pass
        with self._lock:
            self._memory[key] = (time.time() + ttl_seconds, raw)

    def clear(self) -> None:
        with self._lock:
            self._memory.clear()


_cache_instance: CacheService | None = None


def get_cache() -> CacheService:
    global _cache_instance
    if _cache_instance is None:
        settings = get_settings()
        _cache_instance = CacheService(settings.redis_url)
    return _cache_instance
