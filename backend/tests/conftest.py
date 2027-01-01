"""Pytest fixtures providing isolated temp SQLite database, FastAPI TestClient, and offline HTTP mocks."""

import math
import os
from pathlib import Path
import re
import tempfile
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient

_TMP_DIR = tempfile.mkdtemp(prefix="fare_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR) / 'fare_test.db'}"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-fare-suite-32-chars"
os.environ["AFFILIATE_WEBHOOK_SECRET"] = "test-affiliate-secret"
os.environ["ENABLE_TARIFF_ESTIMATES"] = "true"

from app.main import app  # noqa: E402
from app.services.cache import get_cache  # noqa: E402

_OSRM_COORDS_RE = re.compile(r"/route/v1/driving/([-\d.]+),([-\d.]+);([-\d.]+),([-\d.]+)")


def _haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    d_lat = math.radians(lat2 - lat1)
    d_lng = math.radians(lng2 - lng1)
    a = math.sin(d_lat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lng / 2) ** 2
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _offline_http_handler(request: httpx.Request) -> httpx.Response:
    url = str(request.url)
    m = _OSRM_COORDS_RE.search(request.url.path)
    if "router.project-osrm.org" in url and m:
        p_lng, p_lat, d_lng, d_lat = map(float, m.groups())
        straight_m = max(150.0, _haversine_m(p_lat, p_lng, d_lat, d_lng))
        road_m = round(straight_m * 1.28, 1)
        dur_s = round((road_m / 1000.0) * 165.0, 1)
        mid1 = [round(p_lng + (d_lng - p_lng) * 0.33, 6), round(p_lat + (d_lat - p_lat) * 0.33, 6)]
        mid2 = [round(p_lng + (d_lng - p_lng) * 0.66, 6), round(p_lat + (d_lat - p_lat) * 0.66, 6)]
        return httpx.Response(
            200,
            json={
                "code": "Ok",
                "routes": [
                    {
                        "distance": road_m,
                        "duration": dur_s,
                        "legs": [{"summary": "JVLR & Western Express Hwy"}],
                        "geometry": {
                            "type": "LineString",
                            "coordinates": [[p_lng, p_lat], mid1, mid2, [d_lng, d_lat]],
                        },
                    },
                    {
                        "distance": round(road_m * 1.12, 1),
                        "duration": round(dur_s * 1.15, 1),
                        "legs": [{"summary": "LBS Marg"}],
                        "geometry": {
                            "type": "LineString",
                            "coordinates": [[p_lng, p_lat], mid2, [d_lng, d_lat]],
                        },
                    },
                ],
            },
        )

    if "nominatim.openstreetmap.org" in url:
        if "/reverse" in url:
            return httpx.Response(
                200,
                json={
                    "display_name": "Powai, Hiranandani Gardens, Mumbai, Maharashtra",
                    "address": {"suburb": "Powai", "city": "Mumbai", "state": "Maharashtra"},
                },
            )
        return httpx.Response(
            200,
            json=[
                {
                    "display_name": "Powai, Mumbai, Maharashtra",
                    "lat": "19.1197",
                    "lon": "72.9051",
                    "type": "suburb",
                }
            ],
        )

    return httpx.Response(404, json={"detail": "Unmocked external URL in offline test"})


@pytest.fixture(scope="session")
def client() -> TestClient:
    with TestClient(app) as tc:
        yield tc


@pytest.fixture(autouse=True)
def clear_cache_between_tests():
    get_cache().clear()
    yield


@pytest.fixture(autouse=True)
def mock_external_routing_and_geocoding(request: pytest.FixtureRequest):
    if request.node.get_closest_marker("integration"):
        yield
        return

    orig_client = httpx.AsyncClient

    class OfflineMockClient(orig_client):
        def __init__(self, *args, **kwargs):
            if "transport" not in kwargs:
                kwargs["transport"] = httpx.MockTransport(_offline_http_handler)
            super().__init__(*args, **kwargs)

    with patch("app.services.routing.httpx.AsyncClient", OfflineMockClient), patch(
        "app.services.location.httpx.AsyncClient", OfflineMockClient
    ):
        yield
