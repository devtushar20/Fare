# FARE — Real Road Routing Fix Report

**Date:** 2026-12-28  
**Adapted File Paths:**
- `backend/app/services/routing.py` *(adapted from prompt's `backend/app/routing.py`)*
- `web/src/components/FareMap.tsx` *(adapted from prompt's `web/FareMap.tsx`)* + `web/src/App.tsx`, `web/src/types/fare.ts`, `web/src/api/client.ts`, `web/src/components/SearchHeader.tsx`, `web/src/components/CompareSheet.tsx`
- `mobile/src/components/FareMapView.tsx` *(adapted from prompt's `mobile/FareMapView.tsx`)* + `mobile/App.tsx`, `mobile/src/types/fare.ts`, `mobile/src/api/client.ts`, `mobile/src/components/CompareBottomSheet.tsx`

---

## 1. Root Causes of Straight-Line / Fabricated Routes

1. **Fabricated 3-Point Curve in Backend:** `backend/app/services/routing.py` previously contained `_build_curved_fallback_polyline()`, which generated a synthetic 3-point curve and silently returned Haversine `* 1.28` distance under `route_source: "estimated_haversine"` whenever OSRM timed out (`2.8s`) or errored.
2. **Hardcoded 2-Point Straight-Line Fallback in Web:** Both `web/src/App.tsx` (`.catch()` on `fetchRoute`) and `web/src/components/FareMap.tsx` (`routePolyline.length >= 2 ? routePolyline : [[pickup], [dest]]`) fell back to a direct 2-point straight line between pickup and destination whenever routing was loading or failed.
3. **Hardcoded 2-Point Straight-Line Fallback in Mobile:** `mobile/src/components/FareMapView.tsx` had the identical `[[pickup], [destination]]` straight-line fallback, and `mobile/App.tsx` did not fetch road routes on destination selection/pin drag before pressing Compare.
4. **Missing Alternative Route Support & Partial Bounds:** `routing.py` did not pass `alternatives=true` to OSRM, nor expose GeoJSON `LineString` directly alongside alternatives.

---

## 2. Fixes Implemented

### Backend (`backend/app/services/routing.py`, `services/comparison.py`)
- Calls OSRM `/route/v1/driving/{lng1},{lat1};{lng2},{lat2}` with `overview=full`, `geometries=geojson`, `alternatives=true`, `steps=false`, and `osrm_timeout_seconds=5.0`.
- Returns canonical GeoJSON `LineString` (`geometry: { type: "LineString", coordinates: [[lng, lat], ...] }`), `[lat, lng]` `polyline`, actual routing `distance_km`, actual routing `duration_min`, and `alternatives[]`.
- Supports configured secondary real routing providers (`MAPBOX_ACCESS_TOKEN` Mapbox Driving Directions, `GOOGLE_MAPS_API_KEY` Google Directions with encoded polyline decoder).
- When all routing services fail, returns `routing_available: False`, `route_source: "routing_unavailable"`, `distance_km: None`, `duration_min: None`, `geometry: None`, `polyline: []`, and `alternatives: []` — **never** fabricates geometry or presents Haversine distance as road distance, and does not cache failed responses.
- In `comparison.py`, when `distance_km is None` (`routing_unavailable`), distance-based tariff estimates are withheld while live provider checks and deep links remain available.

### Web (`web/src/components/FareMap.tsx`, `App.tsx`, `SearchHeader.tsx`, `CompareSheet.tsx`)
- Renders OSRM/Directions GeoJSON `LineString` geometry directly via Leaflet `L.geoJSON(...)`.
- Renders alternative routes underneath in clickable dashed slate (`#64748B`), allowing one-click switching (`Switch (N)` chip or clicking the dashed line on the map).
- Removed every straight-line `[pickup, destination]` fallback in both `FareMap.tsx` and `App.tsx`.
- Fits map camera to combined GeoJSON route bounds + pickup & destination markers, preserving the separate blue GPS current-location marker and accuracy circle.
- Recalculates road route automatically whenever pickup/destination changes, pins are dragged, tap-on-map sets a pin, or locations are swapped.
- Shows explicit `"Finding road route…"` while loading and `"Road routing unavailable"` / `"Route unavailable"` badges when routing fails.

### Mobile (`mobile/src/components/FareMapView.tsx`, `mobile/App.tsx`, `mobile/src/api/client.ts`)
- Fetches real road route via `POST /api/v1/locations/route` immediately upon pickup/destination change or pin drag.
- Converts GeoJSON `LineString` coordinates (`[lng, lat]` -> `{ latitude, longitude }`) for `react-native-maps` `<Polyline>`, renders clickable dashed alternative routes, fits camera to full route coordinates (`fitToCoordinates`), preserves the blue GPS circle/marker, and displays `"Road routing unavailable"` without drawing any straight line on failure.

---

## 3. Verified Live Mumbai Road Route Tests

Tested live against `http://127.0.0.1:8024/api/v1/locations/route` on 2026-12-28:

| Mumbai Corridor | HTTP | `routing_available` | `route_source` | Road Distance | Duration | GeoJSON `LineString` Vertices | Result |
|---|---|---|---|---|---|---|---|
| Powai → CSMIA T2 | `200` | `true` | `osrm_road` | `6.99 km` | `8 min` | `221` vertices | **PASS** |
| Powai → BKC G Block | `200` | `true` | `osrm_road` | `10.27 km` | `11 min` | `320` vertices | **PASS** |
| Andheri West → Bandra West | `200` | `true` | `osrm_road` | `10.91 km` | `12 min` | `296` vertices | **PASS** |
| Dadar TT → Colaba Gateway | `200` | `true` | `osrm_road` | `11.30 km` | `12 min` | `355` vertices | **PASS** |
| Thane Viviana → Lower Parel | `200` | `true` | `osrm_road` | `32.41 km` | `29 min` | `435` vertices | **PASS** |
| Mock OSRM Multi-Route + Alternatives | unit | `true` | `osrm_road` | `10.42 km` | `27 min` | Primary + 1 alt | **PASS** |
| Simulated Total Routing Outage | unit | `false` | `routing_unavailable` | `null` | `null` | `0` (`[]` — no straight line) | **PASS** |

---

## 4. Remaining Limitations
- Public OSRM (`router.project-osrm.org`) does not reflect real-time Mumbai traffic congestion in `duration_min` and returned `0` alternative routes on the 5 tested Mumbai corridors (alternative rendering was verified via mocked multi-route OSRM JSON). For traffic-aware ETAs and consistent multi-route alternatives in production, configure `MAPBOX_ACCESS_TOKEN`, `GOOGLE_MAPS_API_KEY`, or self-hosted OSRM.
- Live browser visual inspection of Leaflet GeoJSON curves on Chrome was blocked because Chrome remote debugging was not enabled on the host (see `FINAL_BLOCKERS.md`).
