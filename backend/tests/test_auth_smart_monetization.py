"""Tests for Auth, DPDP Privacy/Erasure, Saved Places, Fare Alerts, Price Trends, and Monetization."""

from fastapi.testclient import TestClient

from app.config import get_settings


def test_full_user_lifecycle_dpdp_smart_and_monetization(client: TestClient, monkeypatch):
    # 1. Register user
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "aakash.mumbai@faremobility.in",
            "full_name": "Aakash Mehta",
            "password": "StrongPassword123!",
            "consents": {"location_search": True, "history_retention": True, "analytics": True},
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Wrong password rejected
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "aakash.mumbai@faremobility.in", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401

    # 2. Save Home & Work places + search history
    home = client.post(
        "/api/v1/users/me/saved-places",
        headers=headers,
        json={
            "label": "Home",
            "place_kind": "home",
            "name": "Powai, Hiranandani Gardens",
            "area": "Powai, Mumbai",
            "lat": 19.1197,
            "lng": 72.9051,
        },
    )
    assert home.status_code == 201

    hist = client.post(
        "/api/v1/users/me/history",
        headers=headers,
        json={
            "pickup": {"name": "Powai", "area": "Mumbai", "lat": 19.1197, "lng": 72.9051},
            "destination": {"name": "BKC", "area": "Mumbai", "lat": 19.0653, "lng": 72.8687},
            "distance_km": 9.4,
            "duration_min": 28,
            "lowest_fare_inr": 148,
            "cheapest_provider": "Rapido",
        },
    )
    assert hist.status_code == 201
    assert hist.json()["stored"] is True

    # 3. DPDP Consent withdrawal purges stored history
    withdraw = client.put(
        "/api/v1/users/me/consents",
        headers=headers,
        json={"consents": {"history_retention": False}},
    )
    assert withdraw.status_code == 200
    assert withdraw.json()["consents"]["history_retention"] is False
    hist_after = client.get("/api/v1/users/me/history", headers=headers)
    assert hist_after.json()["history"] == []

    # 4. Sponsored ad is shown to Free user, hidden for FARE Premium
    free_ad = client.get("/api/v1/monetization/ads/slot?city=mumbai", headers=headers)
    assert free_ad.status_code == 200
    assert free_ad.json()["ad"]["disclosure"] == "Sponsored"

    # 5. Create Fare Alert & evaluate against comparison engine
    alert = client.post(
        "/api/v1/smart/alerts",
        headers=headers,
        json={
            "route_label": "Powai → T2",
            "pickup_name": "Powai, Hiranandani Gardens",
            "pickup_lat": 19.1197,
            "pickup_lng": 72.9051,
            "dest_name": "Mumbai Airport Terminal 2 (CSMIA T2)",
            "dest_lat": 19.0974,
            "dest_lng": 72.8745,
            "category": "auto",
            "target_max_fare_inr": 999.0,
        },
    )
    assert alert.status_code == 201

    eval_resp = client.post("/api/v1/smart/alerts/evaluate", headers=headers)
    assert eval_resp.status_code == 200
    assert eval_resp.json()["checked"] == 1
    assert len(eval_resp.json()["triggered"]) == 1

    # 6. Run comparison snapshot and check Price Trends
    cmp_snap = client.post(
        "/api/v1/compare",
        json={
            "pickup": {"name": "Powai, Hiranandani Gardens", "area": "Powai, Mumbai", "lat": 19.1197, "lng": 72.9051},
            "destination": {"name": "Mumbai Airport Terminal 2 (CSMIA T2)", "area": "Mumbai", "lat": 19.0974, "lng": 72.8745},
            "category": "auto",
            "save_snapshot": True,
        },
    )
    assert cmp_snap.status_code == 200

    trends = client.get(
        "/api/v1/smart/price-trends",
        params={
            "pickup_name": "Powai, Hiranandani Gardens",
            "dest_name": "Mumbai Airport Terminal 2 (CSMIA T2)",
        },
    )
    assert trends.status_code == 200
    assert trends.json()["sample_count"] >= 1

    # 7. Referral tracking & webhook conversion
    ref = client.post(
        "/api/v1/monetization/referrals/track",
        headers=headers,
        json={
            "provider_id": "rapido",
            "category": "auto",
            "ride_name": "Rapido Auto",
            "quoted_fare": 110.0,
            "quote_type": "estimated",
            "platform": "web",
        },
    )
    assert ref.status_code == 201
    click_code = ref.json()["click_code"]

    bad_conv = client.post(
        "/api/v1/monetization/referrals/convert",
        headers={"X-Webhook-Secret": "wrong-secret"},
        json={"click_code": click_code, "commission_inr": 15.0},
    )
    assert bad_conv.status_code == 403

    good_conv = client.post(
        "/api/v1/monetization/referrals/convert",
        headers={"X-Webhook-Secret": "test-affiliate-secret"},
        json={"click_code": click_code, "commission_inr": 15.0},
    )
    assert good_conv.status_code == 200
    assert good_conv.json()["converted"] is True

    # 8. Premium upgrade hides sponsored ad (requires ENABLE_DEMO_PREMIUM=true)
    monkeypatch.setenv("ENABLE_DEMO_PREMIUM", "true")
    get_settings.cache_clear()
    try:
        prem = client.post("/api/v1/monetization/premium/activate", headers=headers)
        assert prem.status_code == 200
        assert prem.json()["tier"] == "premium"
    finally:
        monkeypatch.delenv("ENABLE_DEMO_PREMIUM", raising=False)
        get_settings.cache_clear()

    prem_ad = client.get("/api/v1/monetization/ads/slot?city=mumbai", headers=headers)
    assert prem_ad.status_code == 200
    assert prem_ad.json()["ad"] is None

    # 9. Export & Permanent Account Deletion (DPDP Act)
    exp = client.get("/api/v1/users/me/export", headers=headers)
    assert exp.status_code == 200
    assert exp.json()["profile"]["email"] == "aakash.mumbai@faremobility.in"

    deleted = client.delete("/api/v1/users/me", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True

    # Subsequent profile lookup must fail with 401
    after_del = client.get("/api/v1/users/me", headers=headers)
    assert after_del.status_code == 401
