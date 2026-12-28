# FARE — Backend REST API Documentation

**Base Prefix:** `/api/v1`  
**Interactive OpenAPI / Swagger UI:** `GET /docs` (when backend is running)

---

## 1. Health
- `GET /api/v1/health` — Returns service status, environment, active cache backend (`redis` or `memory`), and launch market (`Mumbai, India`).

## 2. Location Engine (`/api/v1/locations`)
- `GET /api/v1/locations/search?q=&anchor_lat=19.1197&anchor_lng=72.9051&limit=8&allow_remote=true`
  - Unified autocomplete merging curated 50+ Mumbai locations, sanitized Nominatim fallback, and nearby localities (`60/minute` rate limit).
- `GET /api/v1/locations/reverse?lat=&lng=&allow_remote=true`
  - Server-side reverse geocoding with cache -> Nominatim -> nearest Mumbai landmark fallback (`40/minute`).
- `GET /api/v1/locations/nearby?lat=&lng=&radius_km=5.0&limit=6`
  - Returns nearby localities with walking distance (`walking_distance_m`) and `walking_minutes`.
- `GET /api/v1/locations/airports`
  - Returns Mumbai Airport Mode shortcuts (CSMIA Terminal 1 & Terminal 2).
- `POST /api/v1/locations/route`
  - Computes OSRM driving route (`distance_km`, `duration_min`, `polyline`, `route_source`) with Haversine road-factor fallback.

## 3. Comparison Engine (`/api/v1/compare`)
- `POST /api/v1/compare`
  - Runs parallel fault-isolated fan-out across `Rapido`, `Uber`, `Ola`, `ONDC Mobility`, and `inDrive` adapters.
  - Request body: `{ pickup, destination, category, sort_by, include_estimates, simulate_outage_providers, platform, save_snapshot }`.
  - Response includes:
    - `route` (coordinates, distance, duration, polyline, `route_source`)
    - `summary` (`total_quotes`, `live_quote_count`, `estimated_quote_count`, `unavailable_providers`, `quote_ttl_seconds`, `transparency_notice`)
    - `recommendations` (`cheapest_comparable`, `fastest_pickup`, `shortest_journey`, `best_value`, `category_benchmarks`)
    - `quotes` (normalized categories, `INR`, `quote_type`, `is_live`, `is_fresh`, `booking_deep_link`)
    - `provider_statuses` (independent adapter health & deep link fallback)
    - `share_code`
- `POST /api/v1/compare/nearby-pickups`
  - Recalculates routes and fetches fresh quotes for nearby pickup alternatives (`0.15 km – 3.0 km`), factoring walking distance and ₹20 feeder buffer beyond 1.2 km.
- `GET /api/v1/compare/share/{share_code}`
  - Retrieves a read-only shared comparison snapshot.

## 4. Provider & ONDC Webhooks (`/api/v1/providers`)
- `GET /api/v1/providers/status` — Lists live credential readiness per provider adapter.
- `POST /api/v1/providers/ondc/on_search` — Beckn protocol asynchronous `/on_search` catalog callback storing quotes in shared cache.

## 5. Authentication (`/api/v1/auth`)
- `POST /api/v1/auth/register` (`10/min`) — Email/password registration with DPDP granular consents.
- `POST /api/v1/auth/login` (`15/min`) — Password authentication returning access + refresh JWTs.
- `POST /api/v1/auth/refresh` — Refreshes access token.
- `POST /api/v1/auth/google` — Verifies Google ID token against `GOOGLE_CLIENT_ID`.
- `POST /api/v1/auth/apple` — Verifies Apple Identity JWT against `https://appleid.apple.com/auth/keys`.

## 6. User Personalization & DPDP Privacy (`/api/v1/users/me`)
- `GET /api/v1/users/me`, `PATCH /api/v1/users/me` — Profile and preferences.
- `PUT /api/v1/users/me/consents` — Update or withdraw DPDP consents (`history_retention=false` immediately purges search history).
- `GET /api/v1/users/me/export` — Export personal data JSON.
- `DELETE /api/v1/users/me` — Permanently delete account and cascade all records.
- `GET / POST / DELETE /api/v1/users/me/saved-places` — Home, Work, Airport, and custom saved places.
- `GET / POST / DELETE /api/v1/users/me/favourite-routes` — Saved routes (up to 3 on free tier; unlimited on Premium).
- `GET / POST / DELETE /api/v1/users/me/history` — Consent-gated search history.

## 7. Smart Features (`/api/v1/smart`)
- `GET / POST / DELETE /api/v1/smart/alerts` — Fare Alerts (up to 2 active on free tier; unlimited on Premium).
- `POST /api/v1/smart/alerts/evaluate` — Evaluates active alerts against fresh comparison quotes.
- `GET /api/v1/smart/price-trends?pickup_name=&dest_name=` — Historical min/avg/max fares and time-series points from `comparison_snapshots`.
- `POST /api/v1/smart/devices/register` — Registers Android (FCM) / iOS (APNs) / Web push tokens.

## 8. Monetization & Analytics (`/api/v1/monetization`, `/api/v1/analytics`)
- `POST /api/v1/monetization/referrals/track` — Logs outbound provider click attribution (`click_code`).
- `POST /api/v1/monetization/referrals/convert` — Secret-protected partner conversion webhook (`X-Webhook-Secret`).
- `GET /api/v1/monetization/referrals/summary` — Clicks, conversion rate, and commission report.
- `GET /api/v1/monetization/ads/slot` — Returns clearly-labelled `Sponsored` slot for free users (`null` for Premium).
- `POST /api/v1/monetization/premium/activate` — Activates FARE Premium entitlement.
- `POST /api/v1/analytics/events` & `GET /api/v1/analytics/kpis` — Privacy-conscious funnel metrics and optional PostHog forwarding.
