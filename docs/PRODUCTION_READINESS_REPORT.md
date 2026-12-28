# FARE — Production Readiness & Verification Report

**Tagline:** *"Enter Once. Compare Everything. Choose Smarter."*  
**Launch Market:** Mumbai, India  
**Verification Date:** 2026-12-28

---

## 1. Observed Verification Results

All automated checks were executed after final source edits:

1. **Backend Test Suite (`backend/tests/`):**
   - Command: `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -v`
   - Result: **12 passed in 6.05s** (exit code `0`), covering:
     - Location sanitization (`sanitize_text` stripping HTML/XSS), offline Mumbai locality search, nearby discovery with walking distances, reverse-geocode landmark fallback, Airport shortcuts.
     - Provider comparison transparency (`is_live=False` on benchmark estimates, zero fabricated quotes in `include_estimates=False` Live Only mode, partial outage isolation across adapters, ONDC `/on_search` webhook ACK, provider status, coordinate-carrying deep links, shared snapshot retrieval).
     - Smart Nearby Pickup recalculation of route distance/duration and fresh quote comparison with ₹20 feeder buffer beyond 1.2 km walking distance.
     - User auth lifecycle, wrong-password rejection, DPDP consent withdrawal purging search history, data export, permanent account deletion (`DELETE /users/me` returning `401` afterward), Fare Alerts creation & evaluation, Price Trends snapshots, secret-gated affiliate conversion webhook, FARE Premium ad-free toggling.
2. **Live HTTP Server & Routing Check (`uvicorn app.main:app`):**
   - `GET /api/v1/health`: `200 OK` (`status: ok`, `cache_backend: memory`, `launch_market: Mumbai, India`)
   - `GET /openapi.json`: **37 OpenAPI paths** registered
   - `POST /api/v1/compare` (Powai → BKC): `200 OK`, `18` comparable normalized quotes, `route_source: osrm_road` (live OSRM driving distance/polyline verified).
3. **Web Application (`web/`):**
   - Command: `npm run build` (`tsc -b && vite build`)
   - Result: **Succeeded (exit code `0`)** in `8.47s`, transforming `1586` modules into `dist/index.html` (`0.86 kB`), `dist/assets/index-K3lra4FD.css` (`40.11 kB`), and `dist/assets/index-Ynqr8NdC.js` (`382.35 kB`).
4. **Mobile Application (`mobile/`):**
   - Command: `npm run typecheck` (`tsc --noEmit`)
   - Result: **Succeeded (exit code `0`)** with zero TypeScript errors across Android & iOS source files.

---

## 2. Deliverable Inventory

- **Preserved Prototype:** `FARE — Multi-Platform Ride Comparison.html`
- **Shared Backend:** `backend/app/` + PostgreSQL/PostGIS DDL `backend/db/schema.sql` + `backend/tests/`
- **Web App:** `web/src/` (React 18 + TypeScript + Vite + Tailwind CSS + Leaflet)
- **Android & iOS App:** `mobile/` (React Native + Expo SDK 52 + TypeScript)
- **Infrastructure & Config:** `.env.example`, `docker-compose.yml`, `backend/Dockerfile`, `web/Dockerfile`
- **Documentation (`docs/`):**
  - `docs/AUDIT_REPORT.md`
  - `docs/ARCHITECTURE_AND_ROADMAP.md`
  - `docs/PROVIDER_INTEGRATIONS.md`
  - `docs/API_SPECIFICATION.md`
  - `docs/SECURITY_AND_DPDP_CHECKLIST.md`
  - `docs/SETUP_AND_DEPLOYMENT.md`
  - `docs/PRODUCTION_READINESS_REPORT.md`

---

## 3. External API & Commercial Onboarding Gates Before Public Mumbai Launch

1. **Live Provider Partner Credentials:**
   - **ONDC Mobility (Recommended):** Register FARE as a Mobility Buyer App (BAP) and populate `ONDC_ENABLED=true`, `ONDC_SUBSCRIBER_ID`, and Ed25519 keys.
   - **Uber:** Obtain `UBER_CLIENT_ID`, `UBER_SERVER_TOKEN`, and written commercial waiver for comparison display (`UBER_PARTNER_APPROVED=true`).
   - **Ola:** Obtain corporate/affiliate `OLA_APP_TOKEN` / `OLA_CORPORATE_TOKEN`.
   - **Rapido / inDrive:** Obtain enterprise B2B partner credentials if/when available; otherwise keep `ENABLE_TARIFF_ESTIMATES=false` for strict live-only supply or clearly display `ESTIMATE` indicators.
2. **Managed Cloud Infrastructure:**
   - Deploy `docker-compose.yml` (or managed RDS PostGIS + ElastiCache Redis + ECS/Cloud Run) behind HTTPS TLS.
   - Configure commercial geocoding/directions SLA (`GOOGLE_MAPS_API_KEY` or `MAPBOX_ACCESS_TOKEN`) for high Mumbai search throughput.
3. **Mobile Store & Push Setup:**
   - Configure Google OAuth Client ID (`GOOGLE_CLIENT_ID`), Apple Services ID / Bundle ID, FCM Server Key, APNs Key, and `.well-known` Universal/App Link verification files (`apple-app-site-association`, `assetlinks.json`), then build signed binaries via `eas build`.
4. **Browser/Device Manual QA:**
   - Note: Automated runs verified backend HTTP/OSRM routing, pytest integration flows, Web TypeScript + Vite build, and Mobile TypeScript compilation. Interactive map/GPS/native-device testing in a live browser (`http://localhost:5173`) and Expo simulator/device should be executed during Mumbai closed beta QA.
