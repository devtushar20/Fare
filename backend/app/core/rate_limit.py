"""Shared SlowAPI rate limiter with safe proxy/serverless IP resolution."""

import os

from fastapi import Request
from slowapi import Limiter

from app.config import get_settings


def get_client_ip(request: Request) -> str:
    """Resolve client IP, trusting x-forwarded-for only on Vercel or when TRUST_PROXY=true."""
    if os.getenv("VERCEL") or get_settings().trust_proxy:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            first = forwarded.split(",")[0].strip()
            if first:
                return first
    if request.client and request.client.host:
        return request.client.host
    return "127.0.0.1"


limiter = Limiter(key_func=get_client_ip)
