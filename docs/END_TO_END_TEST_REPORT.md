# FARE — End-to-End Test Report (Phase 2)

**Date:** 2026-12-28  
**Tested Systems:** Backend (`FastAPI`), Web (`React + TypeScript + Vite + Leaflet`), Mobile (`Expo + React Native`), Live OSRM & Nominatim Services.

---

## 1. Backend Integration & Live HTTP Verification

All tests below ran live against `uvicorn app.main:app` (`http://127.0.0.1:8024/api/v1`) and the `pytest` suite (`23 passed in 8.92s`) **after final code edits**.

| # | Test Name | Expected Result | Actual Result | Status | Evidence / Logs | Fix Applied |
|---|---|---|---|---|---|---|
| 1 | Health & Readiness (`GET /api/v1/health`) | `200 OK` with service status, cache backend, security headers | `200 OK` (`7.8ms`), `cache_backend="memory"`, `launch_market="Mumbai, India"`, headers verified | **PASS** | `live_api_audit.py` | None |
| 2 | Serverless Cold-Start DB Auto-Init (`POST /api/v1/compare` without `lifespan`) | Auto-initializes schema & seed tariffs and returns `200` | Previously failed `500` (`no such table`); after fix returned `200 OK` (`osrm_road`, `10.27 km`) | **PASS** | `test_serverless_no_lifespan_auto_initializes_db` | Added `ensure_db_initialized()` + `resolve_database_url()` in `session.py` & `config.py` |
| 3 | Location Autocomplete Search (`GET /api/v1/locations/search`) | Returns exact Mumbai matches + nearby localities; strips XSS; caches results | `200 OK`, `8` BKC results (cold `247.1ms` -> cached `3.9ms`), `<script>` stripped | **PASS** | `live_api_audit.py` & `test_location_engine.py` | None |
| 4 | Reverse Geocoding (`GET /api/v1/locations/reverse`) | Resolves Mumbai coordinates via Nominatim with offline landmark fallback | `200 OK` -> `"Irani Cafe, Saki Naka"` (`nominatim`); offline T2 fallback -> `"Mumbai Airport Terminal 2"` | **PASS** | `live_api_audit.py` & `test_location_engine.py` | None |
| 5 | Road Routing Across 5 Mumbai Corridors (`POST /api/v1/locations/route`) | Real OSRM GeoJSON `LineString` geometry, road distance & duration across multiple corridors | All 5 corridors `200 OK`, `osrm_road`, `221`–`435` GeoJSON vertices (`6.99 km`–`32.41 km`) | **PASS** | `test_real_mumbai_routes_via_osrm` + live HTTP script | Replaced curved Haversine fallback in `routing.py` with OSRM `alternatives=true` + GeoJSON |
| 6 | Routing-Unavailable Honest Fallback | Never fabricates road geometry or reports Haversine as road distance when routing fails | Returns `routing_available=False`, `route_source="routing_unavailable"`, `distance_km=None`, `polyline=[]`; `POST /compare` returns `200` without fake estimates | **PASS** | `test_routing_unavailable_never_fabricates_geometry_or_haversine_distance` | Made `distance_km`/`duration_min` nullable in `entities.py`/`comparison.py` |
| 7 | Ride Comparison & Estimate Transparency (`POST /api/v1/compare`) | Normalizes all categories (`bike`..`premium`), INR, TTL, recommendations; `is_live=False` on estimates; `Live Only` returns `[]` when no keys configured | `18` quotes (`20.8ms` p50), `live_quote_count=0`, `is_live=False` on all 18; `include_estimates=false` returns `[]` | **PASS** | `test_comparison_and_providers.py` & `live_api_audit.py` | Preloaded `TariffBenchmark` DTOs to eliminate async `Session` contention |
| 8 | Provider Failure & Outage Isolation | Failing/timed-out/outaged provider does not fail comparison; remaining providers still return | `simulate_outage_providers=["uber", "ola"]` cleanly isolated; `ondc` & `rapido` still returned; mocked `503` caught as `integration_status="error"` | **PASS** | `test_partial_provider_outage_isolation` & `test_adapter_timeout_and_http_error_isolation` | None |
| 9 | Quote Expiry & Freshness (`is_fresh`) | Expired quote (`ttl=-10`) has `is_fresh=False`; active quote (`ttl=120`) has `is_fresh=True` | Exact match (`is_fresh=False` vs `True`) | **PASS** | `test_quote_expiry_freshness_flag` | None |
| 10 | Nearby Pickup Recalculation (`POST /api/v1/compare/nearby-pickups`) | Recalculates routes & fetches fresh quotes for 3 nearby spots; adds ₹20 feeder cost beyond `1200m` | `200 OK` (`921.3ms`), `3` alternatives, fresh routes & exact net savings verified | **PASS** | `test_nearby_pickup.py` & `live_api_audit.py` | Preloaded tariff benchmarks once before `asyncio.gather` |
| 11 | Auth, Cross-User Isolation, Consents, Export & Account Deletion | Register, login, reject wrong password (`401`), isolate user resources (`404`), consent withdrawal purges history, export returns JSON, `DELETE /users/me` removes user (`401` after) | All assertions passed (`401`, `404`, `200`, `401` post-delete) | **PASS** | `test_auth_smart_monetization.py` & `live_api_audit.py` | None |
| 12 | Fare Alerts, Price Trends, Referral Tracking & Webhook | Alert triggers when fare <= target; trends aggregate snapshots; wrong webhook secret `403`, valid `200`; Premium hides Sponsored ad | `alert=201`, `eval_trig=1`, `trends_samples=3`, `bad_wh=403`, `good_wh=200`, Premium ad=`null` | **PASS** | `test_auth_smart_monetization.py` & `live_api_audit.py` | Changed `smart.py` alert evaluator to `allow_remote_routing=True` |
| 13 | Malformed ONDC Webhook Payload & Global Error Handler | Malformed JSON returns `400`, not `500` | `400 Bad Request` | **PASS** | `test_malformed_ondc_json_returns_400_not_500` | Added JSON try/except in `providers.py` + global handlers in `main.py` |

---

## 2. Web Application Verification

| # | Test Name | Expected Result | Actual Result | Status | Evidence / Logs | Fix Applied |
|---|---|---|---|---|---|---|
| 1 | Web TypeScript + Vite Production Build (`npm run build`) | Zero TS errors and valid production bundle | `tsc -b && vite build` passed (`1586` modules, `dist/assets/index-Bxvq5e84.js` `385.94 kB`) | **PASS** | `task-390` exited `0` | Fixed `BottomNav.tsx` mobile padding (`px-3 sm:px-4`) for `360px` screens |
| 2 | Live Interactive Chrome Browser QA (Autocomplete, Nearby, Swap, GPS, Map Tap/Drag, Compare Filters, History/Saved, Account, Handoff Modal, Responsive `360px`/`390px`/`430px`/`768px`/`1280px`) | Open `http://127.0.0.1:5173/` in Chrome DevTools and click through every flow & viewport | Browser subagent failed to attach to Chrome: `DevToolsActivePort` missing because Chrome remote debugging (`chrome://inspect/#remote-debugging`) is not enabled on host | **BLOCKED (Host Chrome Debug Port)** | Browser subagent error (`ENOENT ... DevToolsActivePort`); backend/Vite dev servers tested separately via HTTP | Tightened `BottomNav.tsx` horizontal padding (`px-3 sm:px-4`) via static layout review; re-run browser QA once Chrome remote debugging is enabled |

---

## 3. Mobile Verification Summary
See [MOBILE_BUILD_REPORT.md](file:///c:/Users/Aakash/Desktop/Fare/docs/MOBILE_BUILD_REPORT.md):
- `tsc --noEmit`: **PASS**
- `npx expo config --type public`: **PASS**
- `npx expo export --platform android` (`2400` modules, `4.01 MB` Hermes `.hbc`): **PASS**
- Physical device / simulator runtime UI & native APK/IPA store builds: **BLOCKED** (no booted emulator/device, `ANDROID_HOME` unset, no `eas-cli` session, no macOS/Xcode on Windows).
