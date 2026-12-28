"""Ola Partner/Corporate API adapter + Official Deep Links."""

from __future__ import annotations

import httpx

from app.config import get_settings
from app.providers.base import (
    BaseRideProviderAdapter,
    DeepLinkPayload,
    NormalizedQuote,
    ProviderQuoteRequest,
    normalize_category,
)


class OlaAdapter(BaseRideProviderAdapter):
    provider_id = "ola"
    provider_name = "Ola"
    provider_short = "O"
    provider_bg = "#22C55E"
    provider_fg = "#FFFFFF"
    android_store_url = "https://play.google.com/store/apps/details?id=com.olacabs.customer"
    ios_store_url = "https://apps.apple.com/in/app/ola-cabs/id539179365"

    def is_live_configured(self) -> bool:
        settings = get_settings()
        return bool(settings.ola_app_token or settings.ola_corporate_token)

    def build_deep_link(self, req: ProviderQuoteRequest, ride_category: str | None = None) -> DeepLinkPayload:
        settings = get_settings()
        params: dict[str, str | float] = {
            "lat": round(req.pickup_lat, 6),
            "lng": round(req.pickup_lng, 6),
            "drop_lat": round(req.dest_lat, 6),
            "drop_lng": round(req.dest_lng, 6),
            "landing_page": "bk",
            "utm_source": settings.ola_utm_source,
        }
        if ride_category and ride_category != "other":
            params["category"] = ride_category
        qs = self.encode_query(params)
        return DeepLinkPayload(
            app_uri=f"olacabs://app/launch?{qs}",
            universal_link=f"https://book.olacabs.com/?{qs}",
            web_fallback=f"https://book.olacabs.com/?{qs}",
            android_store_url=self.android_store_url,
            ios_store_url=self.ios_store_url,
            supports_prefilled_coords=True,
            handoff_note="Ola deep link passes pickup/drop coordinates and utm_source affiliate tracking.",
        )

    async def fetch_live_quotes(self, req: ProviderQuoteRequest) -> list[NormalizedQuote]:
        settings = get_settings()
        if not self.is_live_configured():
            return []

        url = f"{settings.ola_base_url.rstrip('/')}/v1/products"
        params = {
            "pickup_lat": req.pickup_lat,
            "pickup_lng": req.pickup_lng,
            "drop_lat": req.dest_lat,
            "drop_lng": req.dest_lng,
        }
        headers = {"Accept": "application/json"}
        if settings.ola_app_token:
            headers["X-APP-TOKEN"] = settings.ola_app_token
        if settings.ola_corporate_token:
            headers["X-CORPORATE-TOKEN"] = settings.ola_corporate_token

        async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds) as client:
            resp = await client.get(url, params=params, headers=headers)
            resp.raise_for_status()
            payload = resp.json()

        quotes: list[NormalizedQuote] = []
        for est in payload.get("ride_estimate", []):
            cat_raw = str(est.get("category") or "mini")
            low = est.get("amount_min")
            high = est.get("amount_max")
            if low is None and high is None:
                continue
            low_f = float(low if low is not None else high)
            high_f = float(high if high is not None else low)
            mid = round((low_f + high_f) / 2.0, 2)
            dur_min = max(4, int(round(float(est.get("travel_time_in_minutes") or req.duration_min or 15))))
            cat = normalize_category(cat_raw)
            quotes.append(
                self.make_quote(
                    req=req,
                    ride_category=cat,
                    ride_name=f"Ola {cat_raw.title()}",
                    fare=mid,
                    fare_min=low_f,
                    fare_max=high_f,
                    quote_type="live",
                    estimated_pickup_min=None,
                    journey_duration_min=dur_min,
                    data_source="ola_partner_api_v1",
                    disclaimer="Live estimate from Ola Partner API.",
                    ttl_seconds=settings.quote_ttl_seconds,
                )
            )
        return quotes
