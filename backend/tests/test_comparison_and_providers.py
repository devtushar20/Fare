"""Tests for modular provider adapters, comparison ranking, partial outages, ONDC, and deep links."""

from fastapi.testclient import TestClient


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


def test_partial_provider_outage_isolation(client: TestClient):
    payload = {**POWAI_TO_T2, "simulate_outage_providers": ["uber"], "save_snapshot": False}
    resp = client.post("/api/v1/compare", json=payload)
    assert resp.status_code == 200
    data = resp.json()

    provider_ids = {q["provider_id"] for q in data["quotes"]}
    assert "uber" not in provider_ids
    assert {"rapido", "ola"}.issubset(provider_ids)
    uber_status = next(p for p in data["provider_statuses"] if p["provider_id"] == "uber")
    assert uber_status["integration_status"] == "unavailable"


def test_ondc_on_search_webhook_stores_catalog(client: TestClient):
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
    resp = client.post("/api/v1/providers/ondc/on_search", json=webhook_payload)
    assert resp.status_code == 200
    assert resp.json()["message"]["ack"]["status"] == "ACK"


def test_providers_status_endpoint(client: TestClient):
    resp = client.get("/api/v1/providers/status")
    assert resp.status_code == 200
    ids = {p["provider_id"] for p in resp.json()["providers"]}
    assert {"uber", "ola", "rapido", "indrive", "ondc"}.issubset(ids)
