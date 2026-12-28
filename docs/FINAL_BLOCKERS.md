# FARE — Final Launch Blockers (Mumbai Production Readiness)

**Date:** 2026-12-28

Everything below documents the exact remaining blockers separating the current verified codebase from a public Mumbai launch. No mock data or workarounds are disguised as production readiness.

---

## 1. Critical External Provider & Legal Blockers (Live Quotes)
1. **Uber Commercial Waiver & Server Credentials:**
   - Need `UBER_CLIENT_ID`, `UBER_SERVER_TOKEN`, and written commercial permission under **Uber API Terms Section II B** (`UBER_PARTNER_APPROVED=true`) to enable side-by-side live Uber fares.
2. **Ola Partner / Affiliate Credentials:**
   - Need `OLA_APP_TOKEN` and `OLA_CORPORATE_TOKEN` via Ola corporate/affiliate onboarding (`affiliates@olacabs.com` / `developers.olacabs.com`).
3. **ONDC Mobility BAP Onboarding (Recommended Primary Supply):**
   - Need ONDC Network Registry onboarding (`ONDC_ENABLED=true`, `ONDC_SUBSCRIBER_ID`, `ONDC_UNIQUE_KEY_ID`, `ONDC_SIGNING_PRIVATE_KEY`) to receive real live auto/cab catalog quotes via `/search` -> `/on_search`.
4. **Rapido & inDrive Enterprise Agreements:**
   - Neither offers an open self-service quote API. Need enterprise contract (`RAPIDO_PARTNER_BASE_URL` / `RAPIDO_PARTNER_API_KEY`); inDrive uses peer-to-peer fare bidding (`unavailable` for live external quotes unless a partner feed is negotiated).
5. **Production Policy Decision on Tariff Estimates:**
   - Before launch, decide whether to keep `ENABLE_TARIFF_ESTIMATES=true` (clearly tagged `ESTIMATE`) for un-onboarded providers or set `ENABLE_TARIFF_ESTIMATES=false` so only live connected partners show prices.

---

## 2. Verification & Environment Blockers Observed During Phase 2
1. **Interactive Chrome Browser QA (`BLOCKED`):**
   - Chrome DevTools MCP could not attach (`C:\Users\Aakash\AppData\Local\Google\Chrome\User Data\DevToolsActivePort` missing).
   - **Action to Unblock:** Open Chrome, enable remote debugging at `chrome://inspect/#remote-debugging`, and re-run the interactive browser QA flow across `360px`, `390px`, `430px`, `768px`, and `1280px` viewports plus real GPS permission/map drag tests.
2. **Mobile Native Simulator/Device & Store Builds (`BLOCKED`):**
   - While TypeScript (`tsc --noEmit`), Expo config, and Metro Android Hermes bundle export (`4.01 MB`) all passed, native APK/AAB and IPA compilation + physical device GPS/deep-link/push QA could not run on this Windows host (`ANDROID_HOME` unset, `adb`/`gradle` not on `PATH`, no `eas-cli` login, no macOS/Xcode for iOS).
   - **Action to Unblock:** Run EAS Build (`eas build --platform android` and `eas build --platform ios`) or configure local Android Studio + macOS Xcode, then verify on physical Android & iOS phones with Uber/Ola/Rapido/inDrive installed.

---

## 3. Infrastructure & Compliance Gates Before Public Launch
1. **Managed PostgreSQL + PostGIS & Redis:**
   - Local & serverless tests used SQLite (`/tmp/fare_dev.db` on Vercel) and in-memory caching. Public launch requires persistent PostgreSQL + PostGIS (`backend/db/schema.sql`) and Redis (`REDIS_URL`) so user accounts, rate limits, OSRM caches, and ONDC `/on_search` state persist across instances.
2. **Traffic-Aware Commercial Routing (Optional Upgrade):**
   - Public OSRM (`router.project-osrm.org`) does not reflect real-time Mumbai traffic and returned `0` alternative routes on tested corridors. Configure `MAPBOX_ACCESS_TOKEN` or `GOOGLE_MAPS_API_KEY` (or self-hosted traffic-aware OSRM) for production SLA and consistent multi-route alternatives.
3. **OAuth, Push & Domain Verification:**
   - Configure `GOOGLE_CLIENT_ID`, Apple Services/Bundle IDs, FCM server key, APNs key, `JWT_SECRET_KEY` (64-char random), `AFFILIATE_WEBHOOK_SECRET`, and `.well-known/apple-app-site-association` + `.well-known/assetlinks.json`.
4. **DPDP Act 2023 Regional Localization:**
   - Translate privacy/consent notices into Marathi and Hindi and publish designated DPO grievance contact before general public rollout in Mumbai.
