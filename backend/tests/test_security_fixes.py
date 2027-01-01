"""Security regression tests for Phase 2 hardening."""

import base64
import hashlib
import json
import time
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient
import httpx
import pytest
from starlette.requests import Request

from app.config import Settings, get_settings
from app.core.rate_limit import get_client_ip


def test_production_or_vercel_refuses_placeholder_or_empty_secrets(monkeypatch):
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(
            app_env="production",
            database_url="postgresql+psycopg://fare:pass@db:5432/fare",
            jwt_secret_key="change-me-in-production-use-64-char-random-secret",
            affiliate_webhook_secret="real-webhook-secret-value-123456",
            admin_api_key="real-admin-key-value-123456",
        )

    with pytest.raises(ValueError, match="ADMIN_API_KEY"):
        Settings(
            app_env="production",
            database_url="postgresql+psycopg://fare:pass@db:5432/fare",
            jwt_secret_key="real-jwt-secret-value-32-chars-minimum",
            affiliate_webhook_secret="real-webhook-secret-value-123456",
            admin_api_key="",
        )

    monkeypatch.setenv("VERCEL", "1")
    with pytest.raises(ValueError, match="AFFILIATE_WEBHOOK_SECRET"):
        Settings(
            app_env="development",
            database_url="postgresql+psycopg://fare:pass@db:5432/fare",
            jwt_secret_key="real-jwt-secret-value-32-chars-minimum",
            affiliate_webhook_secret="fare-affiliate-webhook-dev",
            admin_api_key="real-admin-key-value-123456",
        )

    ok = Settings(
        app_env="production",
        database_url="postgresql+psycopg://fare:pass@db:5432/fare",
        jwt_secret_key="real-jwt-secret-value-32-chars-minimum",
        affiliate_webhook_secret="real-webhook-secret-value-123456",
        admin_api_key="real-admin-key-value-123456",
    )
    assert ok.app_env == "production"


def test_premium_activate_returns_403_unless_enabled(client: TestClient):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "prem.guard@faremobility.in",
            "full_name": "Guard User",
            "password": "StrongPassword123!",
            "consents": {"location_search": True},
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    resp = client.post("/api/v1/monetization/premium/activate", headers=headers)
    assert resp.status_code == 403


def test_business_data_endpoints_require_admin_key(client: TestClient, monkeypatch):
    monkeypatch.setenv("ADMIN_API_KEY", "test-admin-secret-999")
    get_settings.cache_clear()
    try:
        assert client.get("/api/v1/monetization/referrals/summary").status_code == 403
        assert client.get("/api/v1/analytics/kpis").status_code == 403

        bad = {"X-Admin-Key": "wrong-key"}
        assert client.get("/api/v1/monetization/referrals/summary", headers=bad).status_code == 403
        assert client.get("/api/v1/analytics/kpis", headers=bad).status_code == 403

        good = {"X-Admin-Key": "test-admin-secret-999"}
        assert client.get("/api/v1/monetization/referrals/summary", headers=good).status_code == 200
        assert client.get("/api/v1/analytics/kpis", headers=good).status_code == 200
    finally:
        monkeypatch.delenv("ADMIN_API_KEY", raising=False)
        get_settings.cache_clear()


def test_ondc_webhook_rejected_when_disabled(client: TestClient):
    resp = client.post(
        "/api/v1/providers/ondc/on_search",
        json={"context": {"transaction_id": "tx-1", "bpp_id": "seller.ondc.in"}, "message": {}},
    )
    assert resp.status_code == 403


def test_ondc_webhook_rejects_mismatched_bpp_id_bad_sig_and_registry_timeout(client: TestClient, monkeypatch):
    private_key = Ed25519PrivateKey.generate()
    pub_b64 = base64.b64encode(private_key.public_key().public_bytes_raw()).decode("ascii")

    payload = {"context": {"transaction_id": "tx-sec-1", "bpp_id": "real-bpp.ondc.in"}, "message": {}}
    raw_body = json.dumps(payload).encode("utf-8")
    created = int(time.time())
    expires = created + 300
    digest_b64 = base64.b64encode(hashlib.blake2b(raw_body, digest_size=64).digest()).decode("ascii")
    signing_str = f"(created): {created}\n(expires): {expires}\ndigest: BLAKE-512={digest_b64}".encode("utf-8")
    sig_b64 = base64.b64encode(private_key.sign(signing_str)).decode("ascii")

    monkeypatch.setenv("ONDC_ENABLED", "true")
    get_settings.cache_clear()
    try:
        # 1. Missing Authorization header
        no_auth = client.post("/api/v1/providers/ondc/on_search", content=raw_body)
        assert no_auth.status_code == 401

        # 2. Subscriber ID in keyId does not match context.bpp_id
        mismatched_auth = (
            f'Signature keyId="imposter.ondc.in|key-1|ed25519",'
            f'algorithm="ed25519",created="{created}",expires="{expires}",'
            f'headers="(created) (expires) digest",signature="{sig_b64}"'
        )
        mismatch = client.post(
            "/api/v1/providers/ondc/on_search",
            content=raw_body,
            headers={"Authorization": mismatched_auth},
        )
        assert mismatch.status_code == 403

        # 3. Registry lookup timeout -> rejected
        valid_auth = (
            f'Signature keyId="real-bpp.ondc.in|key-1|ed25519",'
            f'algorithm="ed25519",created="{created}",expires="{expires}",'
            f'headers="(created) (expires) digest",signature="{sig_b64}"'
        )
        orig_client = httpx.AsyncClient

        class TimeoutRegistryClient(orig_client):
            def __init__(self, *args, **kwargs):
                def _timeout(_req: httpx.Request) -> httpx.Response:
                    raise httpx.ReadTimeout("registry timed out")

                kwargs["transport"] = httpx.MockTransport(_timeout)
                super().__init__(*args, **kwargs)

        with patch("app.providers.ondc_beckn.httpx.AsyncClient", TimeoutRegistryClient):
            timed_out = client.post(
                "/api/v1/providers/ondc/on_search",
                content=raw_body,
                headers={"Authorization": valid_auth},
            )
        assert timed_out.status_code == 401

        # 4. Invalid signature against valid registry key -> rejected
        bad_sig_b64 = base64.b64encode(b"\x00" * 64).decode("ascii")
        bad_sig_auth = (
            f'Signature keyId="real-bpp.ondc.in|key-1|ed25519",'
            f'algorithm="ed25519",created="{created}",expires="{expires}",'
            f'headers="(created) (expires) digest",signature="{bad_sig_b64}"'
        )

        class OkRegistryClient(orig_client):
            def __init__(self, *args, **kwargs):
                def _ok(_req: httpx.Request) -> httpx.Response:
                    return httpx.Response(
                        200,
                        json=[
                            {
                                "subscriber_id": "real-bpp.ondc.in",
                                "ukId": "key-1",
                                "status": "SUBSCRIBED",
                                "signing_public_key": pub_b64,
                            }
                        ],
                    )

                kwargs["transport"] = httpx.MockTransport(_ok)
                super().__init__(*args, **kwargs)

        with patch("app.providers.ondc_beckn.httpx.AsyncClient", OkRegistryClient):
            bad_sig = client.post(
                "/api/v1/providers/ondc/on_search",
                content=raw_body,
                headers={"Authorization": bad_sig_auth},
            )
        assert bad_sig.status_code == 401
    finally:
        monkeypatch.delenv("ONDC_ENABLED", raising=False)
        get_settings.cache_clear()


def _make_request_with_xff(xff: str, client_host: str = "10.0.0.5") -> Request:
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/analytics/events",
        "headers": [(b"x-forwarded-for", xff.encode("latin-1"))],
        "client": (client_host, 12345),
    }
    return Request(scope)


def test_rate_limit_ip_only_trusts_xff_on_vercel_or_trust_proxy(monkeypatch):
    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.delenv("TRUST_PROXY", raising=False)
    get_settings.cache_clear()

    req = _make_request_with_xff("203.0.113.99", client_host="10.0.0.5")
    assert get_client_ip(req) == "10.0.0.5"

    monkeypatch.setenv("TRUST_PROXY", "true")
    get_settings.cache_clear()
    assert get_client_ip(req) == "203.0.113.99"

    monkeypatch.delenv("TRUST_PROXY", raising=False)
    monkeypatch.setenv("VERCEL", "1")
    get_settings.cache_clear()
    assert get_client_ip(req) == "203.0.113.99"

    monkeypatch.delenv("VERCEL", raising=False)
    get_settings.cache_clear()


def test_analytics_events_is_rate_limited(client: TestClient):
    statuses = []
    for i in range(65):
        resp = client.post(
            "/api/v1/analytics/events",
            json={"event_name": "rate_limit_probe", "platform": "web", "properties": {"i": i}},
        )
        statuses.append(resp.status_code)
    assert 202 in statuses
    assert 429 in statuses


def test_simulate_outage_ignored_unless_enabled(client: TestClient):
    async def _fake_route(*_args, **_kwargs):
        return {
            "routing_available": True,
            "route_source": "osrm_road",
            "distance_km": 6.5,
            "duration_min": 18,
            "polyline": [[19.1197, 72.9051], [19.0974, 72.8745]],
            "geometry": {"type": "LineString", "coordinates": [[72.9051, 19.1197], [72.8745, 19.0974]]},
            "alternatives": [],
        }

    with patch("app.services.comparison.compute_route", side_effect=_fake_route):
        resp = client.post(
            "/api/v1/compare",
            json={
                "pickup": {"name": "Powai", "area": "Mumbai", "lat": 19.1197, "lng": 72.9051},
                "destination": {"name": "T2", "area": "Mumbai", "lat": 19.0974, "lng": 72.8745},
                "category": "all",
                "include_estimates": True,
                "simulate_outage_providers": ["uber"],
                "save_snapshot": False,
            },
        )
    assert resp.status_code == 200
    provider_ids = {q["provider_id"] for q in resp.json()["quotes"]}
    assert "uber" in provider_ids
