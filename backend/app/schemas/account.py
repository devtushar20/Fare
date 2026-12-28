"""Pydantic schemas for Accounts, DPDP Privacy, Smart Features, and Monetization."""

from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas.core import GeoPoint


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    phone_e164: str | None = Field(default=None, max_length=20)
    consents: dict[str, bool] = Field(
        default_factory=lambda: {
            "location_search": True,
            "history_retention": True,
            "analytics": False,
            "marketing": False,
        }
    )


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class SocialAuthRequest(BaseModel):
    id_token: str = Field(..., min_length=10)
    full_name: str | None = Field(default=None, max_length=120)


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone_e164: str | None = Field(default=None, max_length=20)
    preferred_currency: Literal["INR"] | None = None
    preferred_category: Literal["all", "bike", "auto", "mini", "hatchback", "sedan", "suv", "premium"] | None = None
    notifications_enabled: bool | None = None


class ConsentsUpdateRequest(BaseModel):
    consents: dict[str, bool]


class SavedPlaceCreate(BaseModel):
    label: str = Field(..., min_length=1, max_length=80)
    place_kind: Literal["home", "work", "airport", "custom"] = "custom"
    name: str = Field(..., min_length=1, max_length=255)
    area: str = Field(default="Mumbai, Maharashtra", max_length=255)
    lat: float = Field(..., ge=-90.0, le=90.0)
    lng: float = Field(..., ge=-180.0, le=180.0)


class FavouriteRouteCreate(BaseModel):
    label: str = Field(..., min_length=1, max_length=120)
    pickup: GeoPoint
    destination: GeoPoint


class SearchHistoryCreate(BaseModel):
    pickup: GeoPoint
    destination: GeoPoint
    distance_km: float | None = Field(default=None, ge=0.0)
    duration_min: int | None = Field(default=None, ge=0)
    lowest_fare_inr: float | None = Field(default=None, ge=0.0)
    cheapest_provider: str | None = Field(default=None, max_length=32)


class FareAlertCreate(BaseModel):
    route_label: str = Field(..., min_length=1, max_length=120)
    pickup_name: str = Field(..., min_length=1, max_length=255)
    pickup_lat: float = Field(..., ge=-90.0, le=90.0)
    pickup_lng: float = Field(..., ge=-180.0, le=180.0)
    dest_name: str = Field(..., min_length=1, max_length=255)
    dest_lat: float = Field(..., ge=-90.0, le=90.0)
    dest_lng: float = Field(..., ge=-180.0, le=180.0)
    category: Literal["bike", "auto", "mini", "hatchback", "sedan", "suv", "premium"] = "auto"
    target_max_fare_inr: float = Field(..., gt=0.0, le=50000.0)


class PushDeviceRegister(BaseModel):
    platform: Literal["android", "ios", "web"]
    device_token: str = Field(..., min_length=8, max_length=512)


class ReferralTrackRequest(BaseModel):
    provider_id: str = Field(..., min_length=2, max_length=32)
    category: str = Field(..., min_length=2, max_length=32)
    ride_name: str = Field(..., min_length=2, max_length=64)
    quoted_fare: float | None = Field(default=None, ge=0.0)
    quote_type: Literal["live", "estimated", "unavailable"] = "estimated"
    platform: Literal["web", "android", "ios"] = "web"


class ReferralConvertRequest(BaseModel):
    click_code: str = Field(..., min_length=4, max_length=32)
    commission_inr: float = Field(..., ge=0.0, le=10000.0)


class AnalyticsEventCreate(BaseModel):
    event_name: str = Field(..., min_length=2, max_length=64)
    platform: Literal["web", "android", "ios"] = "web"
    session_id: str | None = Field(default=None, max_length=64)
    properties: dict = Field(default_factory=dict)
