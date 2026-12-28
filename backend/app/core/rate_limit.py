"""Shared SlowAPI rate limiter with safe proxy/serverless IP resolution."""

from fastapi import Request
from slowapi import Limiter


def get_client_ip(request: Request) -> str:
    """Resolve client IP safely even behind proxies or serverless runtimes where client is None."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    if request.client and request.client.host:
        return request.client.host
    return "127.0.0.1"


limiter = Limiter(key_func=get_client_ip)
