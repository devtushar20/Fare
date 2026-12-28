"""Core Pydantic v2 request/response schemas with strict coordinate & string validation."""

from typing import Literal

from pydantic import BaseModel, Field


class GeoPoint(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    area: str = Field(default="Mumbai, Maharashtra", max_length=255)
    lat: float = Field(..., ge=-90.0, le=90.0)
    lng: float = Field(..., ge=-180.0, le=180.0)


class RouteRequest(BaseModel):
    pickup_lat: float = Field(..., ge=-90.0, le=90.0)
    pickup_lng: float = Field(..., ge=-180.0, le=180.0)
    dest_lat: float = Field(..., ge=-90.0, le=90.0)
    dest_lng: float = Field(..., ge=-180.0, le=180.0)


class CompareRequest(BaseModel):
    pickup: GeoPoint
    destination: GeoPoint
    category: Literal["all", "bike", "auto", "mini", "hatchback", "sedan", "suv", "premium", "other"] = "all"
    sort_by: Literal["price_asc", "pickup_asc", "duration_asc", "provider_asc"] = "price_asc"
    include_estimates: bool = True
    simulate_outage_providers: list[str] = Field(default_factory=list, max_length=5)
    platform: Literal["web", "android", "ios"] = "web"
    save_snapshot: bool = True


class NearbyPickupRequest(BaseModel):
    pickup: GeoPoint
    destination: GeoPoint
    category: Literal["all", "bike", "auto", "mini", "hatchback", "sedan", "suv", "premium", "other"] = "all"
    include_estimates: bool = True
    max_alternatives: int = Field(default=3, ge=1, le=5)
