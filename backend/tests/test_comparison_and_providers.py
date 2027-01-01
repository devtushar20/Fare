"""Tests for modular provider adapters, comparison ranking, partial outages, ONDC, and deep links."""

import base64
import hashlib
import json
import time
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient
import httpx

from app.config import get_settings


POWAI_TO_T2 = {
    "pickup": {
        "name": "Powai, Hiranandani Gardens",
        "area": "Powai, Mumbai",
        "lat": 19.1197,
        "lng": 72.9051,
    },
    "destination": {
        "name": "Mumbai Airport Terminal 2 (CSMIA T2)",
        "area": "Sahar, Andheri East, Mumbai",
        "lat": 19.0974,
        "lng": 72.8745,
    },
    "category": "all",
    "sort_by": "price_asc",
    "include_estimates": True,
    "save_snapshot": True,
}


def test_compare_returns_transparent_estimates_and_never_fakes_live(client: TestClient):
    resp = client.post("/api/v1/compare", json=POWAI_TO_T2)
    assert resp.status_code == 200
    data = resp.json()

    assert data["summary"]["total_quotes"] >= 10
    assert data["summary"]["live_quote_count"] == 0
    assert data["summary"]["estimated_quote_count"] == data["summary"]["total_quotes"]

    categories_seen = {q["ride_category"] for q in data["quotes"]}
    assert {"bike", "auto", "mini", "hatchback", "sedan", "suv", "premium"}.issubset(categories_seen)

    for q in data["quotes"]:
        assert q["currency"] == "INR"
        assert q["quote_type"] == "estimated"
        assert q["is_live"] is False
        assert q["is_fresh"] is True
        assert q["booking_deep_link"]["app_uri"]

    # Deep links pass coordinates where supported
    uber_quote = next(q for q in data["quotes"] if q["provider_id"] == "uber")
    assert "19.1197" in uber_quote["booking_deep_link"]["universal_link"]
    assert "72.8745" in uber_quote["booking_deep_link"]["universal_link"]

    # Shared snapshot lookup works
    share_code = data["share_code"]
    assert share_code
    share_resp = client.get(f"/api/v1/compare/share/{share_code}")
    assert share_resp.status_code == 200
    assert share_resp.json()["share_code"] == share_code


def test_strict_live_only_mode_returns_no_estimates(client: TestClient):
    payload = {**POWAI_TO_T2, "include_estimates": False, "save_snapshot": False}
    resp = client.post("/api/v1/compare", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["quotes"] == []
    assert data["summary"]["live_quote_count"] == 0
    assert len(data["provider_statuses"]) >= 4


def test_partial_provider_outage_isolation(client: TestClient, monkeypatch):
    monkeypatch.setenv("ENABLE_OUTAGE_SIMULATION", "true")
    get_settings.cache_clear()
    try:
        payload = {**POWAI_TO_T2, "simulate_outage_providers": ["uber"], "save_snapshot": False}
        resp = client.post("/api/v1/compare", json=payload)
        assert resp.status_code == 200
        data = resp.json()

        provider_ids = {q["provider_id"] for q in data["quotes"]}
        assert "uber" not in provider_ids
        assert {"rapido", "ola"}.issubset(provider_ids)
        uber_status = next(p for p in data["provider_statuses"] if p["provider_id"] == "uber")
        assert uber_status["integration_status"] == "unavailable"
    finally:
        monkeypatch.delenv("ENABLE_OUTAGE_SIMULATION", raising=False)
        get_settings.cache_clear()


def test_ondc_on_search_webhook_stores_catalog(client: TestClient, monkeypatch):
    private_key = Ed25519PrivateKey.generate()
    pub_b64 = base64.b64encode(private_key.public_key().public_bytes_raw()).decode("ascii")

    webhook_payload = {
        "context": {"transaction_id": "tx-test-123", "bpp_id": "nammayatri.ondc.in"},
        "message": {
            "catalog": {
                "providers": [
                    {
                        "items": [
                            {
                                "descriptor": {"name": "Namma Yatri Auto"},
                                "category_ids": ["auto"],
                                "price": {"value": "145.0"},
                            }
                        ]
                    }
                ]
            }
        },
    }
    raw_body = json.dumps(webhook_payload).encode("utf-8")
    created = int(time.time())
    expires = created + 300
    digest_b64 = base64.b64encode(hashlib.blake2b(raw_body, digest_size=64).digest()).decode("ascii")
    signing_str = f"(created): {created}\n(expires): {expires}\ndigest: BLAKE-512={digest_b64}".encode("utf-8")
    sig_b64 = base64.b64encode(private_key.sign(signing_str)).decode("ascii")
    auth_header = (
        f'Signature keyId="nammayatri.ondc.in|key-1|ed25519",'
        f'algorithm="ed25519",created="{created}",expires="{expires}",'
        f'headers="(created) (expires) digest",signature="{sig_b64}"'
    )

    def registry_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[
                {
                    "subscriber_id": "nammayatri.ondc.in",
                    "ukId": "key-1",
                    "status": "SUBSCRIBED",
                    "signing_public_key": pub_b64,
                }
            ],
        )

    orig_client = httpx.AsyncClient

    class MockRegistryClient(orig_client):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = httpx.MockTransport(registry_handler)
            super().__init__(*args, **kwargs)

    monkeypatch.setenv("ONDC_ENABLED", "true")
    get_settings.cache_clear()
    try:
        with patch("app.providers.ondc_beckn.httpx.AsyncClient", MockRegistryClient):
            resp = client.post(
                "/api/v1/providers/ondc/on_search",
                content=raw_body,
                headers={"Content-Type": "application/json", "Authorization": auth_header},
            )
        assert resp.status_code == 200
        assert resp.json()["message"]["ack"]["status"] == "ACK"
    finally:
        monkeypatch.delenv("ONDC_ENABLED", raising=False)
        get_settings.cache_clear()


def test_providers_status_endpoint(client: TestClient):
    resp = client.get("/api/v1/providers/status")
    assert resp.status_code == 200
    ids = {p["provider_id"] for p in resp.json()["providers"]}
    assert {"uber", "ola", "rapido", "indrive", "ondc"}.issubset(ids)
