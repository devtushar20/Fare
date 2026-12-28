"""Provider adapter contracts, normalization helpers, and base class."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Literal
from urllib.parse import urlencode
import uuid

RideCategory = Literal[
    "bike",
    "auto",
    "mini",
    "hatchback",
    "sedan",
    "suv",
    "premium",
    "other",
]

QuoteType = Literal["live", "estimated", "unavailable"]

CATEGORY_ALIASES: dict[str, RideCategory] = {
    "bike": "bike",
    "moto": "bike",
    "two_wheeler": "bike",
    "auto": "auto",
    "rickshaw": "auto",
    "auto_rickshaw": "auto",
    "mini": "mini",
    "cab / mini": "mini",
    "cab": "mini",
    "go": "mini",
    "uber go": "mini",
    "hatchback": "hatchback",
    "sedan": "sedan",
    "prime sedan": "sedan",
    "suv": "suv",
    "xl": "suv",
    "uberxl": "suv",
    "premium": "premium",
    "premier": "premium",
    "luxe": "premium",
}

CURRENCY_TO_INR = {
    "INR": 1.0,
    "USD": 84.0,
}


def normalize_category(raw: str) -> RideCategory:
    key = (raw or "").strip().lower()
    if key in CATEGORY_ALIASES:
        return CATEGORY_ALIASES[key]
    for token, target in CATEGORY_ALIASES.items():
        if token in key:
            return target
    return "other"


def normalize_to_inr(amount: float, currency: str) -> tuple[float, str]:
    curr = (currency or "INR").upper()
    rate = CURRENCY_TO_INR.get(curr, 1.0)
    return round(amount * rate, 2), "INR"


@dataclass
class ProviderQuoteRequest:
    pickup_lat: float
    pickup_lng: float
    pickup_name: str
    dest_lat: float
    dest_lng: float
    dest_name: str
    distance_km: float | None
    duration_min: int | None
    include_estimates: bool = True
    currency: str = "INR"


@dataclass
class DeepLinkPayload:
    app_uri: str
    universal_link: str
    web_fallback: str
    android_store_url: str
    ios_store_url: str
    supports_prefilled_coords: bool
    handoff_note: str


@dataclass
class NormalizedQuote:
    quote_id: str
    provider_id: str
    provider_name: str
    provider_short: str
    provider_bg: str
    provider_fg: str
    ride_category: RideCategory
    ride_name: str
    fare: float | None
    fare_min: float | None
    fare_max: float | None
    currency: str
    quote_type: QuoteType
    is_live: bool
    estimated_pickup_min: int | None
    journey_duration_min: int | None
    availability: Literal["available", "unavailable", "partner_access_required"]
    quote_timestamp: datetime
    expires_at: datetime
    data_source: str
    disclaimer: str
    booking_deep_link: DeepLinkPayload


@dataclass
class ProviderAdapterResult:
    provider_id: str
    provider_name: str
    provider_short: str
    provider_bg: str
    provider_fg: str
    integration_status: Literal["live_connected", "partner_access_required", "unavailable", "error", "timeout"]
    status_reason: str
    quotes: list[NormalizedQuote] = field(default_factory=list)
    deep_link: DeepLinkPayload | None = None
    latency_ms: int = 0


class BaseRideProviderAdapter(ABC):
    """Independent modular provider adapter interface."""

    provider_id: str
    provider_name: str
    provider_short: str
    provider_bg: str
    provider_fg: str
    android_store_url: str
    ios_store_url: str

    @abstractmethod
    def is_live_configured(self) -> bool:
        """Return True only when authorized official API credentials are present."""

    @abstractmethod
    def build_deep_link(self, req: ProviderQuoteRequest, ride_category: str | None = None) -> DeepLinkPayload:
        """Construct platform deep link and web/store fallbacks."""

    @abstractmethod
    async def fetch_live_quotes(self, req: ProviderQuoteRequest) -> list[NormalizedQuote]:
        """Query the provider's official authorized API. Never scrape or fabricate."""

    def make_quote(
        self,
        req: ProviderQuoteRequest,
        ride_category: str,
        ride_name: str,
        fare: float | None,
        quote_type: QuoteType,
        estimated_pickup_min: int | None,
        journey_duration_min: int | None,
        data_source: str,
        disclaimer: str,
        fare_min: float | None = None,
        fare_max: float | None = None,
        ttl_seconds: int = 120,
        availability: Literal["available", "unavailable", "partner_access_required"] = "available",
    ) -> NormalizedQuote:
        now = datetime.now(timezone.utc)
        norm_cat = normalize_category(ride_category)
        norm_fare = None
        if fare is not None:
            norm_fare, _ = normalize_to_inr(fare, req.currency)
        return NormalizedQuote(
            quote_id=f"{self.provider_id}-{norm_cat}-{uuid.uuid4().hex[:8]}",
            provider_id=self.provider_id,
            provider_name=self.provider_name,
            provider_short=self.provider_short,
            provider_bg=self.provider_bg,
            provider_fg=self.provider_fg,
            ride_category=norm_cat,
            ride_name=ride_name,
            fare=norm_fare,
            fare_min=round(fare_min, 2) if fare_min is not None else norm_fare,
            fare_max=round(fare_max, 2) if fare_max is not None else norm_fare,
            currency="INR",
            quote_type=quote_type,
            is_live=(quote_type == "live"),
            estimated_pickup_min=estimated_pickup_min,
            journey_duration_min=journey_duration_min,
            availability=availability,
            quote_timestamp=now,
            expires_at=now + timedelta(seconds=ttl_seconds),
            data_source=data_source,
            disclaimer=disclaimer,
            booking_deep_link=self.build_deep_link(req, norm_cat),
        )

    @staticmethod
    def encode_query(params: dict[str, str | float | int]) -> str:
        return urlencode({k: v for k, v in params.items() if v is not None})
