"""Tests for Location Engine, Mumbai index, XSS sanitization, reverse geocode, and routing."""

from fastapi.testclient import TestClient

from app.services.location import sanitize_text


def test_sanitize_strips_html_and_xss():
    dirty = '<script>alert("xss")</script>Powai<b>Plaza</b>'
    assert sanitize_text(dirty) == 'alert("xss")PowaiPlaza'


def test_search_mumbai_localities_offline(client: TestClient):
    resp = client.get("/api/v1/locations/search?q=Powai&allow_remote=false")
    assert resp.status_code == 200
    data = resp.json()
    names = [item["name"] for item in data["results"]]
    assert any("Powai" in n for n in names)
    assert any(item["match_type"] == "exact" for item in data["results"])


def test_nearby_localities_discovery(client: TestClient):
    resp = client.get("/api/v1/locations/nearby?lat=19.1197&lng=72.9051&radius_km=5")
    assert resp.status_code == 200
    localities = resp.json()["localities"]
    assert len(localities) >= 3
    for loc in localities:
        assert loc["walking_distance_m"] > 0
        assert loc["walking_minutes"] >= 2


def test_reverse_geocode_mumbai_landmark_fallback(client: TestClient):
    resp = client.get("/api/v1/locations/reverse?lat=19.0974&lng=72.8745&allow_remote=false")
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert "Airport" in data["name"] or "Terminal 2" in data["name"]


def test_airport_shortcuts(client: TestClient):
    resp = client.get("/api/v1/locations/airports")
    assert resp.status_code == 200
    airports = resp.json()["airports"]
    assert len(airports) == 2
    assert any("Terminal 2" in a["name"] for a in airports)
