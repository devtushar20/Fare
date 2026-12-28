"""inDrive adapter — honors closed peer-to-peer bidding model (no public quote API)."""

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


class InDriveAdapter(BaseRideProviderAdapter):
    provider_id = "indrive"
    provider_name = "inDrive"
    provider_short = "in"
    provider_bg = "#A3E635"
    provider_fg = "#171717"
    android_store_url = "https://play.google.com/store/apps/details?id=sinet.startup.inDriver"
    ios_store_url = "https://apps.apple.com/in/app/indrive-save-on-city-rides/id780125801"

    def is_live_configured(self) -> bool:
        settings = get_settings()
        return bool(settings.indrive_partner_base_url and settings.indrive_partner_api_key)

    def build_deep_link(self, req: ProviderQuoteRequest, ride_category: str | None = None) -> DeepLinkPayload:
        return DeepLinkPayload(
            app_uri="indrive://",
            universal_link="https://indrive.com/",
            web_fallback="https://indrive.com/",
            android_store_url=self.android_store_url,
            ios_store_url=self.ios_store_url,
            supports_prefilled_coords=False,
            handoff_note="inDrive uses peer-to-peer rider fare bidding inside its native app; live quotes are unavailable externally.",
        )

    async def fetch_live_quotes(self, req: ProviderQuoteRequest) -> list[NormalizedQuote]:
        settings = get_settings()
        if not self.is_live_configured():
            return []

        url = f"{settings.indrive_partner_base_url.rstrip('/')}/v1/estimates"
        headers = {"Authorization": f"Bearer {settings.indrive_partner_api_key}", "Accept": "application/json"}
        params = {
            "pickup_lat": req.pickup_lat,
            "pickup_lng": req.pickup_lng,
            "drop_lat": req.dest_lat,
            "drop_lng": req.dest_lng,
        }
        async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds) as client:
            resp = await client.get(url, params=params, headers=headers)
            resp.raise_for_status()
            items = resp.json().get("offers", [])

        quotes: list[NormalizedQuote] = []
        for item in items:
            fare = item.get("recommended_fare")
            if fare is None:
                continue
            cat = normalize_category(str(item.get("category") or "mini"))
            quotes.append(
                self.make_quote(
                    req=req,
                    ride_category=cat,
                    ride_name=str(item.get("title") or f"inDrive {cat.title()}"),
                    fare=float(fare),
                    quote_type="live",
                    estimated_pickup_min=item.get("eta_min"),
                    journey_duration_min=req.duration_min,
                    data_source="indrive_partner_api",
                    disclaimer="Live estimate from inDrive Partner API.",
                    ttl_seconds=settings.quote_ttl_seconds,
                )
            )
        return quotes
