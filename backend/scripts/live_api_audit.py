"""Live HTTP integration, security, rate-limit, CORS, and latency verification against running FastAPI."""

from __future__ import annotations

import json
import os
import statistics
import time
import uuid

import httpx

BASE_URL = os.environ.get("FARE_API_URL", "http://127.0.0.1:8000")
API = f"{BASE_URL}/api/v1"


def record(results: list[dict], name: str, expected: str, actual: str, passed: bool, evidence: str = "") -> None:
    results.append(
        {
            "name": name,
            "expected": expected,
            "actual": actual,
            "status": "PASS" if passed else "FAIL",
            "evidence": evidence,
        }
    )


def main() -> None:
    results: list[dict] = []
    client = httpx.Client(timeout=15.0)

    # 1. Health & Security Headers
    t0 = time.perf_counter()
    h = client.get(f"{API}/health")
    h_ms = (time.perf_counter() - t0) * 1000
    sec_headers_ok = (
        h.headers.get("x-content-type-options") == "nosniff"
        and h.headers.get("x-frame-options") == "DENY"
        and "geolocation=(self)" in (h.headers.get("permissions-policy") or "")
    )
    record(
        results,
        "Health & Security Headers",
        "200 OK with nosniff, DENY, Permissions-Policy",
        f"{h.status_code} ({h_ms:.1f}ms), headers_ok={sec_headers_ok}",
        h.status_code == 200 and sec_headers_ok,
        json.dumps(h.json()),
    )

    # 2. CORS Preflight Check
    cors_ok = client.options(
        f"{API}/compare",
        headers={"Origin": "http://127.0.0.1:5173", "Access-Control-Request-Method": "POST"},
    )
    cors_bad = client.options(
        f"{API}/compare",
        headers={"Origin": "https://evil-attacker.example", "Access-Control-Request-Method": "POST"},
    )
    record(
        results,
        "CORS Origin Enforcement",
        "Allowed origin reflected; disallowed origin not allowed",
        f"allowed_hdr={cors_ok.headers.get('access-control-allow-origin')}, evil_hdr={cors_bad.headers.get('access-control-allow-origin')}",
        cors_ok.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"
        and cors_bad.headers.get("access-control-allow-origin") is None,
    )

    # 3. Input Validation & XSS Sanitization
    bad_coord = client.post(
        f"{API}/locations/route",
        json={"pickup_lat": 999.0, "pickup_lng": 72.9, "dest_lat": 19.0, "dest_lng": 72.8},
    )
    xss_search = client.get(f"{API}/locations/search", params={"q": "<script>alert(1)</script>Powai", "allow_remote": False})
    record(
        results,
        "Input Validation & XSS Sanitization",
        "422 on out-of-range latitude; <script> stripped in search query",
        f"bad_coord={bad_coord.status_code}, sanitized_query={xss_search.json().get('query')}",
        bad_coord.status_code == 422 and "<script>" not in (xss_search.json().get("query") or ""),
    )

    # 4. Cache Correctness & Latency (Search & Route)
    t_s1 = time.perf_counter()
    s1 = client.get(f"{API}/locations/search", params={"q": "BKC", "allow_remote": True})
    ms_s1 = (time.perf_counter() - t_s1) * 1000
    t_s2 = time.perf_counter()
    s2 = client.get(f"{API}/locations/search", params={"q": "BKC", "allow_remote": True})
    ms_s2 = (time.perf_counter() - t_s2) * 1000
    record(
        results,
        "Location Search & Cache Hit",
        "200 OK with BKC results; repeat call matches cached payload",
        f"s1={ms_s1:.1f}ms, s2={ms_s2:.1f}ms, count={len(s1.json()['results'])}",
        s1.status_code == 200 and s1.json() == s2.json() and len(s1.json()["results"]) >= 1,
    )

    # 5. Live Route & Reverse Geocode
    rev = client.get(f"{API}/locations/reverse", params={"lat": 19.0974, "lng": 72.8745})
    rt = client.post(
        f"{API}/locations/route",
        json={"pickup_lat": 19.1197, "pickup_lng": 72.9051, "dest_lat": 19.0974, "dest_lng": 72.8745},
    )
    record(
        results,
        "Live Reverse Geocode & Road Routing",
        "200 OK with non-empty address and polyline >= 2 points",
        f"rev={rev.json().get('name')} ({rev.json().get('source')}), route={rt.json().get('distance_km')}km ({rt.json().get('route_source')}, pts={len(rt.json().get('polyline', []))})",
        rev.status_code == 200 and rt.status_code == 200 and len(rt.json().get("polyline", [])) >= 2,
    )

    # 6. Ride Comparison, Provider Failure Isolation & Latencies
    compare_latencies = []
    cmp_payload = {
        "pickup": {"name": "Powai, Hiranandani Gardens", "area": "Powai, Mumbai", "lat": 19.1197, "lng": 72.9051},
        "destination": {"name": "Mumbai Airport Terminal 2 (CSMIA T2)", "area": "Sahar, Mumbai", "lat": 19.0974, "lng": 72.8745},
        "category": "all",
        "sort_by": "price_asc",
        "include_estimates": True,
        "save_snapshot": True,
    }
    last_cmp = None
    for _ in range(3):
        t_c = time.perf_counter()
        r = client.post(f"{API}/compare", json=cmp_payload)
        compare_latencies.append((time.perf_counter() - t_c) * 1000)
        last_cmp = r
    cmp_json = last_cmp.json()
    live_false_all = all(q["quote_type"] == "estimated" and q["is_live"] is False for q in cmp_json["quotes"])
    outage_cmp = client.post(
        f"{API}/compare",
        json={**cmp_payload, "simulate_outage_providers": ["uber", "ola"], "save_snapshot": False},
    )
    outage_provs = {q["provider_id"] for q in outage_cmp.json()["quotes"]}
    record(
        results,
        "Ride Comparison, Transparency & Outage Isolation",
        "Returns estimates cleanly tagged is_live=False; outage isolates uber/ola without failing rapido",
        f"p50={statistics.median(compare_latencies):.1f}ms, quotes={cmp_json['summary']['total_quotes']}, live_false_all={live_false_all}, outage_remaining={sorted(outage_provs)}",
        last_cmp.status_code == 200 and live_false_all and "rapido" in outage_provs and "uber" not in outage_provs,
    )

    # 7. Nearby Pickup Recalculation
    t_nb = time.perf_counter()
    nb = client.post(
        f"{API}/compare/nearby-pickups",
        json={
            "pickup": cmp_payload["pickup"],
            "destination": cmp_payload["destination"],
            "category": "auto",
            "max_alternatives": 3,
        },
    )
    nb_ms = (time.perf_counter() - t_nb) * 1000
    alts = nb.json().get("alternatives", [])
    record(
        results,
        "Smart Nearby Pickup Recalculation",
        "Recalculates routes & fresh quotes for 3 nearby spots",
        f"{nb.status_code} ({nb_ms:.1f}ms), alts={len(alts)}",
        nb.status_code == 200 and len(alts) == 3 and all(a["fresh_quotes_count"] > 0 for a in alts),
    )

    # 8. Auth, Cross-User Isolation, Fare Alerts, Referrals, Export & Account Deletion
    email_a = f"qa_{uuid.uuid4().hex[:8]}@faretest.in"
    email_b = f"qa_{uuid.uuid4().hex[:8]}@faretest.in"
    reg_a = client.post(f"{API}/auth/register", json={"email": email_a, "full_name": "User A", "password": "Password123!"})
    reg_b = client.post(f"{API}/auth/register", json={"email": email_b, "full_name": "User B", "password": "Password123!"})
    tok_a = reg_a.json()["access_token"]
    tok_b = reg_b.json()["access_token"]
    hdr_a = {"Authorization": f"Bearer {tok_a}"}
    hdr_b = {"Authorization": f"Bearer {tok_b}"}

    place_a = client.post(
        f"{API}/users/me/saved-places",
        headers=hdr_a,
        json={"label": "Home", "place_kind": "home", "name": "Powai", "area": "Mumbai", "lat": 19.1197, "lng": 72.9051},
    )
    place_id_a = place_a.json()["id"]
    cross_del = client.delete(f"{API}/users/me/saved-places/{place_id_a}", headers=hdr_b)
    unauth_me = client.get(f"{API}/users/me")
    record(
        results,
        "Authorization & Cross-User Isolation",
        "401 unauthenticated; User B gets 404 deleting User A resource",
        f"unauth={unauth_me.status_code}, cross_del={cross_del.status_code}",
        unauth_me.status_code == 401 and cross_del.status_code == 404,
    )

    # Social Auth Gate (Unconfigured Google / Invalid Apple token)
    g_resp = client.post(f"{API}/auth/google", json={"id_token": "fake-google-token-12345"})
    a_resp = client.post(f"{API}/auth/apple", json={"id_token": "fake-apple-token-12345"})
    record(
        results,
        "Social OAuth Verification Gate",
        "Rejects unconfigured/forged social tokens (501/401)",
        f"google={g_resp.status_code}, apple={a_resp.status_code}",
        g_resp.status_code in (401, 501) and a_resp.status_code in (401, 501),
    )

    # Fare Alert, Trends, Referral & Webhook, Export, Deletion
    al = client.post(
        f"{API}/smart/alerts",
        headers=hdr_a,
        json={
            "route_label": "Powai -> T2",
            "pickup_name": "Powai, Hiranandani Gardens",
            "pickup_lat": 19.1197,
            "pickup_lng": 72.9051,
            "dest_name": "Mumbai Airport Terminal 2 (CSMIA T2)",
            "dest_lat": 19.0974,
            "dest_lng": 72.8745,
            "category": "auto",
            "target_max_fare_inr": 500.0,
        },
    )
    ev = client.post(f"{API}/smart/alerts/evaluate", headers=hdr_a)
    tr = client.get(
        f"{API}/smart/price-trends",
        params={"pickup_name": "Powai, Hiranandani Gardens", "dest_name": "Mumbai Airport Terminal 2 (CSMIA T2)"},
    )
    rf = client.post(
        f"{API}/monetization/referrals/track",
        headers=hdr_a,
        json={"provider_id": "rapido", "category": "auto", "ride_name": "Rapido Auto", "quoted_fare": 108, "quote_type": "estimated", "platform": "web"},
    )
    bad_wh = client.post(
        f"{API}/monetization/referrals/convert",
        headers={"X-Webhook-Secret": "wrong"},
        json={"click_code": rf.json()["click_code"], "commission_inr": 10.0},
    )
    exp = client.get(f"{API}/users/me/export", headers=hdr_a)
    del_a = client.delete(f"{API}/users/me", headers=hdr_a)
    del_b = client.delete(f"{API}/users/me", headers=hdr_b)
    after_del_a = client.get(f"{API}/users/me", headers=hdr_a)
    record(
        results,
        "Alerts, Trends, Referrals, Export & Account Deletion",
        "Alerts evaluate, trends return samples, invalid webhook 403, export succeeds, deleted user returns 401",
        f"alert={al.status_code}, eval_trig={len(ev.json()['triggered'])}, trends_samples={tr.json()['sample_count']}, bad_wh={bad_wh.status_code}, exp={exp.status_code}, after_del={after_del_a.status_code}",
        al.status_code == 201 and ev.status_code == 200 and tr.json()["sample_count"] >= 1 and bad_wh.status_code == 403 and exp.status_code == 200 and del_a.status_code == 200 and del_b.status_code == 200 and after_del_a.status_code == 401,
    )

    # 9. Rate Limiting Enforcement (SlowAPI 10/min on /auth/register)
    rate_codes = []
    for i in range(13):
        rr = client.post(f"{API}/auth/login", json={"email": "nobody@faretest.in", "password": "badpassword"})
        rate_codes.append(rr.status_code)
    # Note: /login limit is 15/min; send 5 more to exceed 15
    for i in range(5):
        rr = client.post(f"{API}/auth/login", json={"email": "nobody@faretest.in", "password": "badpassword"})
        rate_codes.append(rr.status_code)
    record(
        results,
        "API Rate Limit Enforcement (429)",
        "Returns 429 Too Many Requests after exceeding 15/minute on /auth/login",
        f"codes_tail={rate_codes[-4:]}, count_429={rate_codes.count(429)}",
        429 in rate_codes,
    )

    print(json.dumps(results, indent=2))
    failed = [r for r in results if r["status"] != "PASS"]
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
