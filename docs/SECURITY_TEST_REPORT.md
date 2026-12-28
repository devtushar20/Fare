# FARE — Security & Performance Test Report

**Date:** 2026-12-28  
**Target:** FastAPI Backend (`http://127.0.0.1:8024/api/v1`), Web (`web/src/`), Mobile (`mobile/src/`)

---

## 1. Security Verification Matrix

| # | Test Name | Expected Result | Actual Result | Status | Evidence / Notes |
|---|---|---|---|---|---|
| 1 | Security Response Headers | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy: geolocation=(self)` | Verified present on `/api/v1/health` | **PASS** | `live_api_audit.py` (`Health & Security Headers`) |
| 2 | CORS Origin Enforcement | Allowed origin (`http://127.0.0.1:5173`) receives ACAO header; arbitrary origin (`https://evil-attacker.example`) rejected (`400`, no ACAO) | `allowed_hdr=http://127.0.0.1:5173`, `evil_hdr=None` | **PASS** | `live_api_audit.py` (`CORS Origin Enforcement`) |
| 3 | Input Validation (`422` & `400`) | Out-of-bounds lat `999.0` rejected with `422`; malformed ONDC JSON rejected with `400` (not `500`) | `bad_coord=422`, malformed ONDC=`400` | **PASS** | `live_api_audit.py` & `test_road_routing_and_500_fixes.py` |
| 4 | XSS Sanitization (Backend + Frontend) | `<script>` tags stripped from search queries/Nominatim responses; React JSX escapes all strings | `<script>alert(1)</script>Powai` -> `alert(1)Powai`; no `innerHTML` or `dangerouslySetInnerHTML` in React apps | **PASS** | `test_sanitize_strips_html_and_xss` & `live_api_audit.py` |
| 5 | Auth, Wrong Password & Cross-User Isolation | Unauthenticated `/users/me` returns `401`; wrong password `401`; User B deleting User A saved place returns `404` | `unauth=401`, wrong pass=`401`, `cross_del=404` | **PASS** | `test_auth_smart_monetization.py` & `live_api_audit.py` |
| 6 | Social OAuth Signature Gate | Forged/unconfigured Google & Apple tokens rejected (`501`/`401`) | `google=501`, `apple=401` | **PASS** | `live_api_audit.py` (`Social OAuth Verification Gate`) |
| 7 | API Rate Limiting (`slowapi`) | Exceeding `15/minute` on `/auth/login` triggers `429 Too Many Requests` | `codes_tail=[401, 429, 429, 429]` | **PASS** | Shared `backend/app/core/rate_limit.py` verified |
| 8 | Affiliate Conversion Webhook Secret | Missing/wrong `X-Webhook-Secret` returns `403 Forbidden`; valid secret updates conversion | Wrong secret=`403`; valid=`200 converted=True` | **PASS** | `test_auth_smart_monetization.py` & `live_api_audit.py` |
| 9 | Secret Handling & Log Redaction | No API keys in `web/` or `mobile/`; `RedactingFilter` masks `token/password/secret` and coordinates in `fare` logs | Confirmed zero secrets in `web/`/`mobile/`; verified `RedactingFilter` active on `fare` logger | **PASS** | `backend/app/core/logging_utils.py` |
| 10 | DPDP Consent Withdrawal, Export & Erasure | Withdrawing `history_retention` purges stored history; `export` returns JSON; `DELETE /users/me` cascades & invalidates token (`401`) | History cleared (`[]`), export `200`, post-delete `/users/me`=`401` | **PASS** | `test_auth_smart_monetization.py` & `live_api_audit.py` |

---

## 2. Performance & Caching Verification

| # | Metric / Test | Observed Result | Status | Notes |
|---|---|---|---|---|
| 1 | `/api/v1/health` Latency | `7.8 ms` | **PASS** | Synchronous fast health check |
| 2 | Location Search Cold vs Cache Hit | Cold `247.1 ms` -> Cached `3.9 ms` (`8` results, identical payload) | **PASS** | `CacheService` TTL cache (`600s` on search) |
| 3 | Ride Comparison Median Latency (`p50`) | `20.8 ms` (with cached OSRM road route + 18 normalized tariff estimates across 5 adapters) | **PASS** | Preloaded tariff DTOs + async `asyncio.gather` |
| 4 | Nearby Pickup Recalculation (Baseline + 3 Alts) | `921.3 ms` (4 route evaluations + 4 comparison fan-outs) | **PASS** | Parallel `asyncio.gather` across candidates |
| 5 | Live OSRM Road Routing (5 Mumbai Corridors) | `200 OK` across all 5 (`6.99 km`–`32.41 km`, `221`–`435` GeoJSON vertices) | **PASS** | Cached `600s` on success; failures never cached |
| 6 | Web Production Bundle Size | `index-Bxvq5e84.js` `385.94 kB` (`113.29 kB` gzip), `index-DvuXuAKk.css` `40.42 kB` (`11.66 kB` gzip) | **PASS** | Built via Vite 6.4.6 (`tsc -b && vite build`) |

---

## 3. Production Hardening Gaps (Before Public Launch)
1. **Redis Cache Persistence:** Local verification ran with `cache_backend=memory`. Production multi-worker/serverless deploys require managed Redis (`REDIS_URL`) so rate limits, OSRM caches, and ONDC `/on_search` callbacks share state across workers.
2. **PostgreSQL + PostGIS Connection:** Local verification ran on SQLite. Production must run against PostgreSQL + PostGIS using `backend/db/schema.sql`.
3. **Production Secret Rotation & TLS:** Replace default dev `JWT_SECRET_KEY` and `AFFILIATE_WEBHOOK_SECRET` and terminate HTTPS TLS at edge/load balancer.
