# FARE — Complete Project Audit Report

**Audited Artifact:** `FARE — Multi-Platform Ride Comparison.html` (1,710 lines, 78,833 bytes)  
**Audit Date:** 2026-12-28  
**Target Market:** Mumbai, India (Initial Launch)

---

## 1. Executive Summary

The existing FARE project is a well-crafted, single-file HTML/CSS/JS interactive prototype (`FARE — Multi-Platform Ride Comparison.html`) that demonstrates the core visual identity, map-first layout, one-page pickup/destination search UX, high-accuracy GPS workflow, multi-category ride comparison sheet, and provider deep-link modal.

However, it is currently a **client-only static prototype** with no backend server, no persistent database, no real provider API adapters, no authentication or DPDP Act 2023 compliance controls, and no native Android/iOS builds.

---

## 2. Detailed Component Audit

### 2.1 Existing Frontend Architecture
- **Implementation:** Single monolithic HTML file (`1,710` lines) using CDN Tailwind CSS (`cdn.tailwindcss.com`), Leaflet `1.9.4`, Lucide icons (`unpkg.com/lucide@latest`), Google Fonts (`Inter`), and inline vanilla JS.
- **Strengths:** Clean component separation in DOM (`header#search-panel-wrapper`, `#map`, right map controls, `main` bottom sheets `#view-compare` / `#view-history` / `#view-saved`, floating bottom `<nav>`, `#handoff-modal`). Zero build dependencies for quick previewing.
- **Limitations:** Cannot scale to multi-platform shared types, component reuse, automated unit/UI tests, bundle optimization, or strict CSP without CDN script evaluation.

### 2.2 UI & Design System (To Preserve)
- **Visual Direction:** Map-first, mobile-first layout (`max-w-[420px]` floating search panel and bottom sheets on desktop; edge-to-edge with safe-area padding on mobile).
- **Color Palette:**
  - Brand Green: `#16A34A` (`brand-dark`: `#15803D`, `brand-soft`: `#DCFCE7`)
  - Neutrals: `ink` `#171717`, `muted` `#737373`, `subtle` `#F5F6F5`, `line` `#E5E7EB`, map backdrop `#0b131e`
- **Elevation & Surfaces:** `glass-light` (`rgba(255,255,255,0.94)` + blur), `glass-dark` (`rgba(17,24,39,0.72)` + blur), `rounded-[24px]`/`[26px]`/`[28px]` cards, layered natural shadows (`shadow-card`, `shadow-dropdown`, `shadow-float`, `shadow-nav`).
- **Bottom Navigation:** 4 tabs (`Home`, `Compare`, `History`, `Saved`) in a centered floating glass pill.

### 2.3 Existing Map Implementation
- **Implementation:** Leaflet with Esri World Imagery satellite tiles (default) and OpenStreetMap fallback (auto-switches after 3 `tileerror` events, plus manual Layers toggle).
- **Strengths:** Draggable `Pickup` and `Destination` markers, GPS accuracy circle (`L.circle`), route fit bounds, zoom +/- controls, satellite/street switcher.
- **Issues Identified:**
  1. **Synthetic Route Geometry:** `updateMapMarkers()` draws a 3-point quadratic-like curve (`midLat = (p[0] + d[0]) / 2 + 0.004`) rather than actual road geometry.
  2. **Destination Drag Missing Reverse Geocode:** Dragging `pMarker` calls `reverseGeocodeCoords()`, whereas dragging `dMarker` sets raw text `"Pinned destination (lat, lng)"` without reverse geocoding.
  3. **No Tap-on-Map Selection:** Users cannot tap/click anywhere on the map to place or adjust pickup/destination without first having a marker and dragging it.
  4. **No Distinct Current GPS Dot:** When a user moves pickup away from their live GPS coordinates, the blue GPS dot disappears instead of staying visible separately from the pickup pin.

### 2.4 GPS & Reverse Geocoding Implementation
- **Implementation:** `detectGPSLocation()` uses `navigator.geolocation.watchPosition` (`enableHighAccuracy: true`, `timeout: 12000`, `maximumAge: 0`), targets `<= 35m` accuracy (or 8s settle fallback), and calls Nominatim directly from browser JS (`https://nominatim.openstreetmap.org/reverse`) with `sessionStorage` caching.
- **Issues Identified:**
  1. **Direct Browser Nominatim Requests:** Browsers cannot set a custom `User-Agent` header required by Nominatim usage policy, and client IPs risk rate-limiting (`1 req/s` shared across NAT/mobile IPs). Reverse geocoding must be proxied and cached server-side.
  2. **Intermediate Refining State:** While `accuracy > 35m`, `pickupLoc` is mutated with `id: 'gps-refining'` without preserving or updating reverse-geocoded display cleanly if the watch completes late.

### 2.5 Location Search & Nearby Localities
- **Implementation:** 23 hardcoded `MUMBAI_PLACES` entries merged with client-side Nominatim search (`query + ' Mumbai'`) and `NEARBY` suggestions within `6.5 km` Haversine radius.
- **Issues Identified:**
  1. **Limited Offline/Local Coverage:** Only 23 places; missing major Mumbai railway/metro corridors, CSMIA Airport terminals/gates, BKC blocks, Thane/Navi Mumbai hubs, hospitals, and landmarks.
  2. **High-Risk XSS via `innerHTML`:** `renderDropdown()`, `renderCompareView()`, `renderHistory()`, and `renderSavedPlaces()` interpolate unescaped remote strings (`loc.name`, `loc.area`, `item.pName`) directly into `innerHTML` and inline `onclick='selectSuggestion(...)'` handlers. A crafted Nominatim result could execute arbitrary JS.
  3. **No Saved Places / Recent Searches in Inline Dropdown:** Home, Work, and recent searches do not appear directly underneath the focused input.
  4. **No Smart Nearby Pickup Fare Comparison:** Nearby places are only autocomplete suggestions; there is no route recalculation + fresh quote comparison + walking distance + net savings analysis.

### 2.6 Ride Comparison Logic & Provider Integrations
- **Implementation:** `RIDE_CATALOG` (18 hardcoded formulas across `Rapido`, `Uber`, `Ola`, `inDrive`; categories `Bike`, `Auto`, `Cab / Mini`, `Sedan`, `SUV`, `Premium`). Distance is `haversine * 1.28` and duration assumes flat `23 km/h`.
- **Issues Identified:**
  1. **Static Client Formulas:** Prices are computed via static hardcoded formulas in the browser (`item.base + km * item.perKm + min * item.perMin`). While labelled "Illustrative Estimates", there is no backend integration layer, no official partner API adapters, no quote TTL/freshness tracking, and no `live` vs `estimated` vs `unavailable` provider status contract.
  2. **Deep-Link Handoff Gap:** `openHandoffModal()` displays a formatted scheme preview (`rapido://?pickup=...`), but `launchDeepLink()` navigates to `pm.scheme` **without coordinates or destination parameters**, and the web fallback points to generic root URLs (`https://m.uber.com/`) without pre-filled pickup/dropoff query parameters.
  3. **Partial Outage Simulation in Production UI:** A `"Test Outage"` button for inDrive is exposed directly in the main user compare bar instead of graceful real per-provider outage handling + developer test controls.
  4. **Swap Bug:** `swapLocations()` does not reset `gpsAccuracyMeters` / `accuracyLayer`, leaving a stale GPS accuracy ring around a swapped non-GPS pickup.

### 2.7 Missing Platform Capabilities
- **Backend & Database:** No FastAPI REST API, no PostgreSQL/PostGIS spatial persistence, no Redis caching.
- **Auth & Privacy:** No user accounts, Google/Apple Sign-In, DPDP Act 2023 granular consent, data export, or account deletion.
- **Smart Startup Features:** No Fare Alerts, Price History/Trends, Airport Mode shortcuts, Best Value / Fastest / Shortest cards, or Share Comparison links.
- **Monetization & Analytics:** No referral click attribution, non-intrusive clearly-labelled sponsored slots, FARE Premium gating, or privacy-conscious funnel telemetry.
- **Mobile Apps:** No React Native (Android / iOS) codebase.

---

## 3. Audit Disposition & Preservation Strategy

1. **Preserve Original Reference:** Keep `FARE — Multi-Platform Ride Comparison.html` intact in the repository root as the V1 baseline reference.
2. **Preserve Brand & UX DNA:** Carry forward the exact color tokens, card radii, glassmorphism, floating search header with one-page inline dropdowns, and 4-tab bottom pill navigation into both the Vite React Web app (`web/`) and React Native Expo Mobile app (`mobile/`).
3. **Fix All Security & Functional Defects:** Eliminate `innerHTML` XSS via React declarative rendering and strict backend Pydantic validation; proxy geocoding/routing through FastAPI with caching and rate limiting; implement proper coordinate-carrying deep links and fallback URLs; isolate provider failures cleanly.
