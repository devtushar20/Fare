"""Tests for Smart Nearby Pickup route recalculation and net savings logic."""

from fastapi.testclient import TestClient


def test_nearby_pickup_recalculates_routes_and_accounts_for_walking(client: TestClient):
    payload = {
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
        "category": "auto",
        "include_estimates": True,
        "max_alternatives": 3,
    }
    resp = client.post("/api/v1/compare/nearby-pickups", json=payload)
    assert resp.status_code == 200
    data = resp.json()

    assert len(data["alternatives"]) == 3
    for alt in data["alternatives"]:
        assert alt["walking_distance_m"] >= 150
        assert alt["recalculated_distance_km"] > 0
        assert alt["fresh_quotes_count"] >= 1
        # Verify feeder buffer rule when walk > 1200m
        if alt["walking_distance_m"] > 1200:
            assert alt["feeder_cost_estimate_inr"] == 20.0
        else:
            assert alt["feeder_cost_estimate_inr"] == 0.0
        expected_net = round(alt["gross_saving_inr"] - alt["feeder_cost_estimate_inr"], 2)
        assert alt["net_saving_inr"] == expected_net
