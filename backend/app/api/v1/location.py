"""Location search, reverse geocoding, airport shortcuts, nearby discovery, and road routing."""

from fastapi import APIRouter, Query, Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.schemas.core import RouteRequest
from app.services.location import (
    AIRPORT_SHORTCUTS,
    discover_nearby_localities,
    reverse_geocode,
    search_locations,
)
from app.services.routing import compute_route

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/locations", tags=["Location Engine"])


@router.get("/search")
@limiter.limit("60/minute")
async def autocomplete_locations(
    request: Request,
    q: str = Query(default="", max_length=100),
    anchor_lat: float = Query(default=19.1197, ge=-90.0, le=90.0),
    anchor_lng: float = Query(default=72.9051, ge=-180.0, le=180.0),
    limit: int = Query(default=8, ge=1, le=15),
    allow_remote: bool = Query(default=True),
) -> dict:
    return await search_locations(
        query=q,
        anchor_lat=anchor_lat,
        anchor_lng=anchor_lng,
        limit=limit,
        allow_remote=allow_remote,
    )


@router.get("/reverse")
@limiter.limit("40/minute")
async def reverse_geocode_endpoint(
    request: Request,
    lat: float = Query(..., ge=-90.0, le=90.0),
    lng: float = Query(..., ge=-180.0, le=180.0),
    allow_remote: bool = Query(default=True),
) -> dict:
    return await reverse_geocode(lat=lat, lng=lng, allow_remote=allow_remote)


@router.get("/nearby")
@limiter.limit("60/minute")
async def nearby_localities(
    request: Request,
    lat: float = Query(..., ge=-90.0, le=90.0),
    lng: float = Query(..., ge=-180.0, le=180.0),
    radius_km: float = Query(default=5.0, ge=0.2, le=20.0),
    limit: int = Query(default=6, ge=1, le=15),
) -> dict:
    return {
        "anchor": {"lat": lat, "lng": lng},
        "radius_km": radius_km,
        "localities": discover_nearby_localities(lat=lat, lng=lng, radius_km=radius_km, limit=limit),
    }


@router.get("/airports")
async def airport_shortcuts() -> dict:
    return {"city": "Mumbai", "airports": AIRPORT_SHORTCUTS}


@router.post("/route")
@limiter.limit("60/minute")
async def calculate_route(request: Request, payload: RouteRequest) -> dict:
    return await compute_route(
        pickup_lat=payload.pickup_lat,
        pickup_lng=payload.pickup_lng,
        dest_lat=payload.dest_lat,
        dest_lng=payload.dest_lng,
    )
