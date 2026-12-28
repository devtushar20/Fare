"""Rapido enterprise/partner adapter + Deep Links."""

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


class RapidoAdapter(BaseRideProviderAdapter):
    provider_id = "rapido"
    provider_name = "Rapido"
    provider_short = "R"
    provider_bg = "#FACC15"
    provider_fg = "#171717"
    android_store_url = "https://play.google.com/store/apps/details?id=com.rapido.passenger"
    ios_store_url = "https://apps.apple.com/in/app/rapido-bike-taxi-auto-cabs/id1198464606"

    def is_live_configured(self) -> bool:
        settings = get_settings()
        return bool(settings.rapido_partner_base_url and settings.rapido_partner_api_key)

    def build_deep_link(self, req: ProviderQuoteRequest, ride_category: str | None = None) -> DeepLinkPayload:
        mode = ride_category if ride_category in ("bike", "auto") else "ride"
        pickup_coord = f"{req.pickup_lat:.6f},{req.pickup_lng:.6f}"
        drop_coord = f"{req.dest_lat:.6f},{req.dest_lng:.6f}"
        app_uri = f"rapido://{mode}?type={mode}&pickup={pickup_coord}&drop={drop_coord}"
        return DeepLinkPayload(
            app_uri=app_uri,
            universal_link="https://www.rapido.bike/",
            web_fallback="https://www.rapido.bike/",
            android_store_url=self.android_store_url,
            ios_store_url=self.ios_store_url,
            supports_prefilled_coords=True,
            handoff_note="Rapido has no public web booking flow; native app URI opens Rapido on mobile or redirects to app store.",
        )

    async def fetch_live_quotes(self, req: ProviderQuoteRequest) -> list[NormalizedQuote]:
        settings = get_settings()
        if not self.is_live_configured():
            return []

        url = f"{settings.rapido_partner_base_url.rstrip('/')}/v1/quotes"
        headers = {"Authorization": f"Bearer {settings.rapido_partner_api_key}", "Accept": "application/json"}
        body = {
            "pickup": {"lat": req.pickup_lat, "lng": req.pickup_lng, "address": req.pickup_name},
            "drop": {"lat": req.dest_lat, "lng": req.dest_lng, "address": req.dest_name},
        }
        async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds) as client:
            resp = await client.post(url, json=body, headers=headers)
            resp.raise_for_status()
            items = resp.json().get("quotes", [])

        quotes: list[NormalizedQuote] = []
        for item in items:
            fare = item.get("estimated_fare")
            if fare is None:
                continue
            cat = normalize_category(str(item.get("service_type") or "bike"))
            quotes.append(
                self.make_quote(
                    req=req,
                    ride_category=cat,
                    ride_name=str(item.get("display_name") or f"Rapido {cat.title()}"),
                    fare=float(fare),
                    quote_type="live",
                    estimated_pickup_min=item.get("eta_minutes"),
                    journey_duration_min=item.get("duration_minutes") or req.duration_min,
                    data_source="rapido_partner_b2b",
                    disclaimer="Live estimate from Rapido Partner API.",
                    ttl_seconds=settings.quote_ttl_seconds,
                )
            )
        return quotes
