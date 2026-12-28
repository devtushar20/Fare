"""Road routing engine using OSRM GeoJSON driving directions and configured secondary providers.

Never fabricates road geometry and never presents Haversine straight-line distance
as road distance when routing services fail.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config import get_settings
from app.services.cache import get_cache

logger = logging.getLogger("fare.routing")


def _decode_google_polyline(encoded: str) -> list[list[float]]:
    """Decode Google Maps encoded polyline into [lng, lat] GeoJSON coordinate pairs."""
    coords: list[list[float]] = []
    index = 0
    lat = 0
    lng = 0
    length = len(encoded)
    while index < length:
        for is_lng in (False, True):
            shift = 0
            result = 0
            while index < length:
                b = ord(encoded[index]) - 63
                index += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            delta = ~(result >> 1) if (result & 1) else (result >> 1)
            if is_lng:
                lng += delta
            else:
                lat += delta
        coords.append([round(lng / 1e5, 6), round(lat / 1e5, 6)])
    return coords


def _geojson_to_polyline(coords: list[list[float]]) -> list[list[float]]:
    """Convert GeoJSON LineString [lng, lat] coordinates to [lat, lng] polyline points."""
    return [[round(float(pt[1]), 6), round(float(pt[0]), 6)] for pt in coords if len(pt) >= 2]


def _extract_osrm_route(route_obj: dict[str, Any]) -> dict[str, Any] | None:
    geom = route_obj.get("geometry") or {}
    raw_coords = geom.get("coordinates") or []
    if geom.get("type") != "LineString" or len(raw_coords) < 2:
        return None
    dist_m = float(route_obj.get("distance") or 0.0)
    dur_s = float(route_obj.get("duration") or 0.0)
    legs = route_obj.get("legs") or []
    summary = ""
    if legs and isinstance(legs[0], dict):
        summary = str(legs[0].get("summary") or "").strip()

    clean_coords = [[round(float(pt[0]), 6), round(float(pt[1]), 6)] for pt in raw_coords if len(pt) >= 2]
    if len(clean_coords) < 2:
        return None

    return {
        "distance_km": round(dist_m / 1000.0, 2),
        "duration_min": 0 if dist_m == 0 else max(1, int(round(dur_s / 60.0))),
        "summary": summary or "Driving route",
        "geometry": {
            "type": "LineString",
            "coordinates": clean_coords,
        },
        "polyline": _geojson_to_polyline(clean_coords),
    }


async def _fetch_osrm_routes(
    pickup_lat: float,
    pickup_lng: float,
    dest_lat: float,
    dest_lng: float,
) -> dict[str, Any] | None:
    settings = get_settings()
    coords = f"{pickup_lng},{pickup_lat};{dest_lng},{dest_lat}"
    url = f"{settings.osrm_base_url.rstrip('/')}/route/v1/driving/{coords}"
    params = {
        "overview": "full",
        "geometries": "geojson",
        "alternatives": "true",
        "steps": "false",
    }
    try:
        async with httpx.AsyncClient(timeout=settings.osrm_timeout_seconds) as client:
            resp = await client.get(url, params=params)
        if resp.status_code != 200:
            logger.warning("OSRM returned non-200 status=%s", resp.status_code)
            return None
        data = resp.json()
        if data.get("code") != "Ok":
            logger.warning("OSRM returned routing code=%s", data.get("code"))
            return None

        parsed_routes = [
            parsed
            for parsed in (_extract_osrm_route(r) for r in (data.get("routes") or []))
            if parsed is not None
        ]
        if not parsed_routes:
            return None

        primary = parsed_routes[0]
        return {
            "routing_available": True,
            "route_source": "osrm_road",
            "status_message": "Real road route computed via OSRM driving directions.",
            "distance_km": primary["distance_km"],
            "duration_min": primary["duration_min"],
            "summary": primary["summary"],
            "geometry": primary["geometry"],
            "polyline": primary["polyline"],
            "alternatives": parsed_routes[1:3],
        }
    except Exception as exc:
        logger.warning("OSRM routing request failed: %s", type(exc).__name__)
        return None


async def _fetch_mapbox_routes(
    pickup_lat: float,
    pickup_lng: float,
    dest_lat: float,
    dest_lng: float,
) -> dict[str, Any] | None:
    settings = get_settings()
    if not settings.mapbox_access_token:
        return None
    coords = f"{pickup_lng},{pickup_lat};{dest_lng},{dest_lat}"
    url = f"https://api.mapbox.com/directions/v5/mapbox/driving/{coords}"
    params = {
        "geometries": "geojson",
        "overview": "full",
        "alternatives": "true",
        "access_token": settings.mapbox_access_token,
    }
    try:
        async with httpx.AsyncClient(timeout=settings.osrm_timeout_seconds) as client:
            resp = await client.get(url, params=params)
        if resp.status_code != 200:
            logger.warning("Mapbox Directions returned status=%s", resp.status_code)
            return None
        data = resp.json()
        parsed_routes = [
            parsed
            for parsed in (_extract_osrm_route(r) for r in (data.get("routes") or []))
            if parsed is not None
        ]
        if not parsed_routes:
            return None
        primary = parsed_routes[0]
        return {
            "routing_available": True,
            "route_source": "mapbox_road",
            "status_message": "Real road route computed via Mapbox Directions.",
            "distance_km": primary["distance_km"],
            "duration_min": primary["duration_min"],
            "summary": primary["summary"],
            "geometry": primary["geometry"],
            "polyline": primary["polyline"],
            "alternatives": parsed_routes[1:3],
        }
    except Exception as exc:
        logger.warning("Mapbox Directions request failed: %s", type(exc).__name__)
        return None


async def _fetch_google_routes(
    pickup_lat: float,
    pickup_lng: float,
    dest_lat: float,
    dest_lng: float,
) -> dict[str, Any] | None:
    settings = get_settings()
    if not settings.google_maps_api_key:
        return None
    url = "https://maps.googleapis.com/maps/api/directions/json"
    params = {
        "origin": f"{pickup_lat},{pickup_lng}",
        "destination": f"{dest_lat},{dest_lng}",
        "mode": "driving",
        "alternatives": "true",
        "key": settings.google_maps_api_key,
    }
    try:
        async with httpx.AsyncClient(timeout=settings.osrm_timeout_seconds) as client:
            resp = await client.get(url, params=params)
        if resp.status_code != 200:
            logger.warning("Google Directions returned status=%s", resp.status_code)
            return None
        data = resp.json()
        if data.get("status") != "OK":
            logger.warning("Google Directions status=%s", data.get("status"))
            return None

        parsed_routes = []
        for r in data.get("routes") or []:
            encoded = (r.get("overview_polyline") or {}).get("points")
            legs = r.get("legs") or []
            if not encoded or not legs:
                continue
            coords = _decode_google_polyline(encoded)
            if len(coords) < 2:
                continue
            dist_m = sum(float((leg.get("distance") or {}).get("value") or 0.0) for leg in legs)
            dur_s = sum(float((leg.get("duration") or {}).get("value") or 0.0) for leg in legs)
            parsed_routes.append(
                {
                    "distance_km": round(dist_m / 1000.0, 2),
                    "duration_min": 0 if dist_m == 0 else max(1, int(round(dur_s / 60.0))),
                    "summary": str(r.get("summary") or "Driving route"),
                    "geometry": {"type": "LineString", "coordinates": coords},
                    "polyline": _geojson_to_polyline(coords),
                }
            )
        if not parsed_routes:
            return None
        primary = parsed_routes[0]
        return {
            "routing_available": True,
            "route_source": "google_road",
            "status_message": "Real road route computed via Google Directions.",
            "distance_km": primary["distance_km"],
            "duration_min": primary["duration_min"],
            "summary": primary["summary"],
            "geometry": primary["geometry"],
            "polyline": primary["polyline"],
            "alternatives": parsed_routes[1:3],
        }
    except Exception as exc:
        logger.warning("Google Directions request failed: %s", type(exc).__name__)
        return None


async def compute_route(
    pickup_lat: float,
    pickup_lng: float,
    dest_lat: float,
    dest_lng: float,
    allow_remote: bool = True,
) -> dict[str, Any]:
    """Compute real road route geometry (GeoJSON LineString), distance, duration, and alternatives."""
    cache = get_cache()
    cache_key = f"road_route_v2:{pickup_lat:.4f},{pickup_lng:.4f}->{dest_lat:.4f},{dest_lng:.4f}"
    cached = cache.get_json(cache_key)
    if cached and cached.get("routing_available"):
        return cached

    if allow_remote:
        for provider_fn in (_fetch_osrm_routes, _fetch_mapbox_routes, _fetch_google_routes):
            result = await provider_fn(pickup_lat, pickup_lng, dest_lat, dest_lng)
            if result is not None:
                cache.set_json(cache_key, result, ttl_seconds=600)
                return result

    return {
        "routing_available": False,
        "route_source": "routing_unavailable",
        "status_message": "Road routing service unavailable. Unable to retrieve road route geometry or driving distance.",
        "distance_km": None,
        "duration_min": None,
        "summary": None,
        "geometry": None,
        "polyline": [],
        "alternatives": [],
    }
