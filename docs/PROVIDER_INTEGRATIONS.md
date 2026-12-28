# FARE — Provider Integrations & Official API Investigation

This document records the actual technical and legal integration status for each mobility provider in India (Mumbai launch market), adhering strictly to FARE's policy against scraping private endpoints, bypassing auth, or fabricating live fares.

---

## 1. Integration Matrix

| Provider | Official API Availability | Auth / Onboarding Requirement | Terms / Legal Constraints | Deep Link Capability | Current FARE Adapter Status |
|---|---|---|---|---|---|
| **Uber** | `GET /v1.2/estimates/price` & `GET /v1.2/estimates/time` (Uber Ride Requests API) | OAuth 2.0 Bearer / Server Token via Uber Developer Dashboard + Partnership Approval | **Uber API Terms Section II B** prohibits using Uber API pricing data for direct side-by-side price comparison without an explicit commercial agreement / waiver. | **Universal Link:** `https://m.uber.com/ul/?action=setPickup&pickup[latitude]=...&dropoff[latitude]=...` + `uber://` URI scheme | Adapter implemented (`backend/app/providers/uber.py`). Live API enabled only when `UBER_SERVER_TOKEN` + `UBER_PARTNER_APPROVED=true`; otherwise reports `partner_access_required` + verified coordinate deep link. |
| **Ola** | Ola Corporate / Partner APIs (`https://devapi.olacabs.com`, staging `https://devapi-stg.olacabs-dev.in`) | Invite-only `X-CORPORATE-TOKEN` / `X-APP-TOKEN` via `affiliates@olacabs.com` / `developers.olacabs.com` | Commercial affiliate / corporate partner agreement required for production quote access. | **App URI:** `olacabs://app/launch?lat=...&lng=...&drop_lat=...&drop_lng=...&utm_source=...`<br>**Web:** `https://book.olacabs.com/?...` | Adapter implemented (`backend/app/providers/ola.py`). Live API enabled when `OLA_APP_TOKEN` + `OLA_CORPORATE_TOKEN` configured; otherwise `partner_access_required` + deep link. |
| **Rapido** | No public self-service developer API. B2B/Corporate program via `rapido.bike` enterprise onboarding. | Institutional partnership agreement (`RAPIDO_PARTNER_API_KEY` + enterprise endpoint) | Private mobile endpoints use authenticated protobuf payloads; scraping is strictly prohibited. | **URI Scheme:** `rapido://ride?type=bike&pickup={lat},{lng}&drop={lat},{lng}` / `rapido://auto?...`<br>**Web:** `https://www.rapido.bike/` | Adapter implemented (`backend/app/providers/rapido.py`). Reports `partner_access_required` until enterprise credentials are set; verified deep link + Play Store/App Store fallback ready. |
| **inDrive** | Closed peer-to-peer ("name your price") marketplace. No public API or ONDC participation documented. | Direct B2B partnership required (`INDRIVE_PARTNER_API_KEY`). | No public fare quote endpoint; prices are bid-negotiated between rider and driver. | **URI Scheme:** `indrive://` (no reliable public coordinate query standard)<br>**Web:** `https://indrive.com/` | Adapter implemented (`backend/app/providers/indrive.py`). Explicitly flags `unavailable` / `bid_model_no_public_api` for live price retrieval while providing safe app/web redirection. |
| **ONDC Mobility (Beckn)** *(e.g. Namma Yatri, Yatri Sathi, ONDC Sellers)* | **Open Network Specification:** Beckn Protocol (`POST /search` -> async webhook `POST /on_search`) | ONDC Registry subscription (`ONDC_SUBSCRIBER_ID`, Ed25519 signing keys, BAP onboarding) | Open protocol governed by ONDC Network Policy; transparent buyer-app (BAP) integration path for Mumbai autos & cabs. | Seller fulfillment / ONDC buyer-app booking flow or partner deep link | **Recommended primary live-supply path for India launch.** Beckn BAP adapter (`backend/app/providers/ondc_beckn.py`) implemented with `/search` payload builder & `/on_search` webhook receiver. |

---

## 2. Important Clarification on Deep Links vs Live Fares

Per official Uber and Ola documentation, **deep links and universal links are strictly outbound handoff mechanisms**. They **cannot** return live prices or driver ETAs to FARE. FARE never claims a deep link supplies live pricing.

---

## 3. Quote Transparency Model

Every item returned by `/api/v1/compare` includes:
- `quote_type`:
  - `"live"` — Received directly from an authorized provider HTTP API or ONDC `/on_search` webhook within TTL (`<= 120s`).
  - `"estimated"` — Indicative range/value computed from **configurable public regional tariff parameters** (MMRTA Mumbai auto/taxi tariffs & open category distance/time rules) when `include_estimates=true` and `ENABLE_TARIFF_ESTIMATES=true`. Always tagged **`ESTIMATE · Not a live provider quote`**.
  - `"unavailable"` — Provider live quote could not be retrieved (missing partner access, timeout, or circuit open). Shown cleanly with reason and direct handoff link where supported.

---

## 4. Remaining External Credentials Required for Live Production Quotes

1. **Uber:** Apply via Uber for Business / Partner Integrations (`UBER_CLIENT_ID`, `UBER_SERVER_TOKEN`, written comparison-display waiver under Section II B).
2. **Ola:** Request affiliate & ride-estimate API keys via `affiliates@olacabs.com` (`OLA_APP_TOKEN`, `OLA_CORPORATE_TOKEN`, `OLA_UTM_SOURCE`).
3. **Rapido:** Apply via Rapido Corporate / Institutional Partnerships (`RAPIDO_PARTNER_BASE_URL`, `RAPIDO_PARTNER_API_KEY`).
4. **ONDC (Recommended):** Register FARE as a Mobility BAP (`ONDC_SUBSCRIBER_ID`, `ONDC_UNIQUE_KEY_ID`, `ONDC_PRIVATE_KEY`, gateway URL) to unlock open-network auto/cab quotes in Mumbai.
5. **inDrive:** Contact inDrive Business Development for any future affiliate/API program (`INDRIVE_PARTNER_API_KEY`).
6. **Maps / Geocoding (Optional Upgrade):** Google Maps Places/Directions (`GOOGLE_MAPS_API_KEY`) or Mapbox (`MAPBOX_ACCESS_TOKEN`) for commercial SLA beyond public Nominatim/OSRM rate limits.
