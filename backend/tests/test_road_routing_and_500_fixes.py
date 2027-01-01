"""Regression tests for HTTP 500 fixes, serverless DB auto-init, and real GeoJSON road routing."""

import asyncio
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import Settings, get_settings, resolve_database_url
import app.db.session as sess_mod
from app.main import app
from app.services.routing import compute_route


def test_database_url_normalization_and_serverless_tmp_relocation():
    assert resolve_database_url("postgres://user:pass@host:5432/fare") == "postgresql+psycopg://user:pass@host:5432/fare"
    assert resolve_database_url("postgresql://user:pass@host:5432/fare") == "postgresql+psycopg://user:pass@host:5432/fare"
    with patch.dict(os.environ, {"VERCEL": "1"}):
        assert resolve_database_url("sqlite:///./fare_dev.db") == "sqlite:////tmp/fare_dev.db"


def test_serverless_no_lifespan_auto_initializes_db(client: TestClient):
    orig_engine = sess_mod.engine
    orig_session = sess_mod.SessionLocal
    orig_init_url = sess_mod._initialized_url
    try:
        tmp = tempfile.mkdtemp(prefix="fare_nolifespan_")
        new_engine = create_engine(f"sqlite:///{Path(tmp) / 'cold.db'}", connect_args={"check_same_thread": False})
        sess_mod.engine = new_engine
        sess_mod.SessionLocal = sessionmaker(bind=new_engine, autoflush=False, autocommit=False, expire_on_commit=False)
        sess_mod._initialized_url = None

        no_lifespan_client = TestClient(app, raise_server_exceptions=False)
        resp = no_lifespan_client.post(
            "/api/v1/compare",
            json={
                "pickup": {"name": "Powai", "lat": 19.1197, "lng": 72.9051},
                "destination": {"name": "BKC", "lat": 19.0653, "lng": 72.8687},
            },
        )
        assert resp.status_code == 200
        assert resp.json()["summary"]["total_quotes"] >= 1
    finally:
        sess_mod.engine = orig_engine
        sess_mod.SessionLocal = orig_session
        sess_mod._initialized_url = orig_init_url


def test_malformed_ondc_json_returns_400_not_500(client: TestClient, monkeypatch):
    monkeypatch.setenv("ONDC_ENABLED", "true")
    get_settings.cache_clear()
    try:
        resp = client.post(
            "/api/v1/providers/ondc/on_search",
            content="not-valid-json",
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 400
    finally:
        monkeypatch.delenv("ONDC_ENABLED", raising=False)
        get_settings.cache_clear()


def test_osrm_geojson_road_routing_and_alternatives():
    async def _run():
        def handler(request: httpx.Request) -> httpx.Response:
            assert "alternatives=true" in str(request.url)
            assert "geometries=geojson" in str(request.url)
            return httpx.Response(
                200,
                json={
                    "code": "Ok",
                    "routes": [
                        {
                            "distance": 10420.0,
                            "duration": 1620.0,
                            "legs": [{"summary": "JVLR & Western Express Hwy"}],
                            "geometry": {
                                "type": "LineString",
                                "coordinates": [
                                    [72.9051, 19.1197],
                                    [72.8920, 19.1140],
                                    [72.8790, 19.1060],
                                    [72.8745, 19.0974],
                                ],
                            },
                        },
                        {
                            "distance": 11300.0,
                            "duration": 1800.0,
                            "legs": [{"summary": "LBS Marg & Santacruz Chembur Link"}],
                            "geometry": {
                                "type": "LineString",
                                "coordinates": [
                                    [72.9051, 19.1197],
                                    [72.9120, 19.1010],
                                    [72.8745, 19.0974],
                                ],
                            },
                        },
                    ],
                },
            )

        orig_client = httpx.AsyncClient

        class MockClient(orig_client):
            def __init__(self, *args, **kwargs):
                kwargs["transport"] = httpx.MockTransport(handler)
                super().__init__(*args, **kwargs)

        with patch("app.services.routing.httpx.AsyncClient", MockClient):
            res = await compute_route(19.1197, 72.9051, 19.0974, 72.8745, allow_remote=True)

        assert res["routing_available"] is True
        assert res["route_source"] == "osrm_road"
        assert res["distance_km"] == 10.42
        assert res["duration_min"] == 27
        assert res["geometry"]["type"] == "LineString"
        assert len(res["geometry"]["coordinates"]) == 4
        assert len(res["alternatives"]) == 1
        assert res["alternatives"][0]["summary"] == "LBS Marg & Santacruz Chembur Link"

    asyncio.run(_run())


def test_routing_unavailable_never_fabricates_geometry_or_haversine_distance(client: TestClient):
    async def _run():
        def fail_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(503, json={"message": "OSRM unavailable"})

        orig_client = httpx.AsyncClient

        class FailClient(orig_client):
            def __init__(self, *args, **kwargs):
                kwargs["transport"] = httpx.MockTransport(fail_handler)
                super().__init__(*args, **kwargs)

        no_secondary = Settings(mapbox_access_token="", google_maps_api_key="")
        with patch("app.services.routing.get_settings", return_value=no_secondary), patch(
            "app.services.routing.httpx.AsyncClient", FailClient
        ):
            res = await compute_route(19.1197, 72.9051, 19.0974, 72.8745, allow_remote=True)
            assert res["routing_available"] is False
            assert res["route_source"] == "routing_unavailable"
            assert res["distance_km"] is None
            assert res["duration_min"] is None
            assert res["geometry"] is None
            assert res["polyline"] == []

            # Compare endpoint must also stay 200 without fabricating Haversine distance or crashing DB snapshot
            cmp_resp = client.post(
                "/api/v1/compare",
                json={
                    "pickup": {"name": "Powai", "lat": 19.1197, "lng": 72.9051},
                    "destination": {"name": "T2", "lat": 19.0974, "lng": 72.8745},
                    "save_snapshot": True,
                },
            )
            assert cmp_resp.status_code == 200
            data = cmp_resp.json()
            assert data["route"]["routing_available"] is False
            assert data["route"]["distance_km"] is None
            assert data["route"]["polyline"] == []
            assert data["quotes"] == []  # No distance-based tariff estimates when road distance unavailable

    asyncio.run(_run())


@pytest.mark.integration
def test_real_mumbai_routes_via_osrm(client: TestClient):
    """Test multiple actual Mumbai corridors end-to-end against real OSRM road routing."""
    corridors = [
        ("Powai -> CSMIA T2", (19.1197, 72.9051), (19.0974, 72.8745)),
        ("Powai -> BKC", (19.1197, 72.9051), (19.0653, 72.8687)),
        ("Andheri West -> Bandra West", (19.1398, 72.8256), (19.0596, 72.8295)),
        ("Dadar -> Colaba Gateway", (19.0178, 72.8478), (18.9220, 72.8347)),
    ]
    for label, (p_lat, p_lng), (d_lat, d_lng) in corridors:
        r = client.post(
            "/api/v1/locations/route",
            json={"pickup_lat": p_lat, "pickup_lng": p_lng, "dest_lat": d_lat, "dest_lng": d_lng},
        )
        assert r.status_code == 200, label
        body = r.json()
        assert body["routing_available"] is True, label
        assert body["route_source"] == "osrm_road", label
        assert body["geometry"]["type"] == "LineString", label
        assert len(body["geometry"]["coordinates"]) >= 25, f"{label} had too few road vertices"
        assert body["distance_km"] > 0 and body["duration_min"] > 0, label
