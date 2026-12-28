"""Road routing engine (OSRM public/self-hosted with Haversine road-factor fallback)."""

from __future__ import annotations

from typing import Any

import httpx

from app.config import get_settings
from app.services.cache import get_cache
from app.services.location import haversine_km


def _build_curved_fallback_polyline(
    pickup_lat: float,
    pickup_lng: float,
    dest_lat: float,
    dest_lng: float,
) -> list[list[float]]:
    mid_lat = (pickup_lat + dest_lat) / 2.0 + 0.003
    mid_lng = (pickup_lng + dest_lng) / 2.0 - 0.002
    return [
        [pickup_lat, pickup_lng],
        [round(mid_lat, 6), round(mid_lng, 6)],
        [dest_lat, dest_lng],
    ]


async def compute_route(
    pickup_lat: float,
    pickup_lng: float,
    dest_lat: float,
    dest_lng: float,
    allow_remote: bool = True,
) -> dict[str, Any]:
    """Compute driving distance, duration, and road geometry polyline."""
    cache = get_cache()
    cache_key = f"route:{pickup_lat:.4f},{pickup_lng:.4f}->{dest_lat:.4f},{dest_lng:.4f}"
    cached = cache.get_json(cache_key)
    if cached:
        return cached

    settings = get_settings()
    if allow_remote:
        coords = f"{pickup_lng},{pickup_lat};{dest_lng},{dest_lat}"
        url = f"{settings.osrm_base_url.rstrip('/')}/route/v1/driving/{coords}"
        params = {"overview": "full", "geometries": "geojson"}
        try:
            async with httpx.AsyncClient(timeout=2.8) as client:
                resp = await client.get(url, params=params)
                if resp.status_code == 200:
                    data = resp.json()
                    routes = data.get("routes") or []
                    if routes:
                        r0 = routes[0]
                        distance_km = max(0.5, round(float(r0["distance"]) / 1000.0, 2))
                        # Adjust OSRM optimistic free-flow speed slightly for Mumbai urban traffic
                        raw_min = float(r0["duration"]) / 60.0
                        duration_min = max(4, int(round(raw_min * 1.25)))
                        raw_coords = (r0.get("geometry") or {}).get("coordinates") or []
                        polyline = [[round(pt[1], 6), round(pt[0], 6)] for pt in raw_coords if len(pt) >= 2]
                        if len(polyline) < 2:
                            polyline = _build_curved_fallback_polyline(pickup_lat, pickup_lng, dest_lat, dest_lng)
                        result = {
                            "distance_km": distance_km,
                            "duration_min": duration_min,
                            "polyline": polyline,
                            "route_source": "osrm_road",
                        }
                        cache.set_json(cache_key, result, ttl_seconds=600)
                        return result
        except Exception:
            pass

    straight_km = haversine_km(pickup_lat, pickup_lng, dest_lat, dest_lng)
    est_road_km = max(0.6, round(straight_km * 1.28, 2))
    est_min = max(5, int(round((est_road_km / 23.0) * 60.0 + 3)))
    result = {
        "distance_km": est_road_km,
        "duration_min": est_min,
        "polyline": _build_curved_fallback_polyline(pickup_lat, pickup_lng, dest_lat, dest_lng),
        "route_source": "estimated_haversine",
    }
    cache.set_json(cache_key, result, ttl_seconds=180)
    return result
