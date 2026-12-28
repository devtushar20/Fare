"""Uber Ride Requests API adapter + Official Universal/Deep Links."""

from __future__ import annotations

import asyncio
from urllib.parse import quote

import httpx

from app.config import get_settings
from app.providers.base import (
    BaseRideProviderAdapter,
    DeepLinkPayload,
    NormalizedQuote,
    ProviderQuoteRequest,
    normalize_category,
)


class UberAdapter(BaseRideProviderAdapter):
    provider_id = "uber"
    provider_name = "Uber"
    provider_short = "U"
    provider_bg = "#171717"
    provider_fg = "#FFFFFF"
    android_store_url = "https://play.google.com/store/apps/details?id=com.ubercab"
    ios_store_url = "https://apps.apple.com/in/app/uber-request-a-ride/id368677368"

    def is_live_configured(self) -> bool:
        settings = get_settings()
        return bool(settings.uber_server_token and settings.uber_partner_approved)

    def build_deep_link(self, req: ProviderQuoteRequest, ride_category: str | None = None) -> DeepLinkPayload:
        settings = get_settings()
        client_id = settings.uber_client_id or "YOUR_UBER_CLIENT_ID"
        query_parts = [
            f"client_id={quote(client_id)}",
            "action=setPickup",
            f"pickup[latitude]={req.pickup_lat:.6f}",
            f"pickup[longitude]={req.pickup_lng:.6f}",
            f"pickup[nickname]={quote(req.pickup_name)}",
            f"dropoff[latitude]={req.dest_lat:.6f}",
            f"dropoff[longitude]={req.dest_lng:.6f}",
            f"dropoff[nickname]={quote(req.dest_name)}",
        ]
        qs = "&".join(query_parts)
        return DeepLinkPayload(
            app_uri=f"uber://?{qs}",
            universal_link=f"https://m.uber.com/ul/?{qs}",
            web_fallback=f"https://m.uber.com/looking/?{qs}",
            android_store_url=self.android_store_url,
            ios_store_url=self.ios_store_url,
            supports_prefilled_coords=True,
            handoff_note="Uber official Universal Link passes pickup and dropoff coordinates directly.",
        )

    async def fetch_live_quotes(self, req: ProviderQuoteRequest) -> list[NormalizedQuote]:
        settings = get_settings()
        if not self.is_live_configured():
            return []

        headers = {"Authorization": f"Token {settings.uber_server_token}", "Accept-Language": "en_IN"}
        price_params = {
            "start_latitude": req.pickup_lat,
            "start_longitude": req.pickup_lng,
            "end_latitude": req.dest_lat,
            "end_longitude": req.dest_lng,
        }
        time_params = {
            "start_latitude": req.pickup_lat,
            "start_longitude": req.pickup_lng,
        }

        async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds) as client:
            price_req = client.get("https://api.uber.com/v1.2/estimates/price", params=price_params, headers=headers)
            time_req = client.get("https://api.uber.com/v1.2/estimates/time", params=time_params, headers=headers)
            price_resp, time_resp = await asyncio.gather(price_req, time_req)

        price_resp.raise_for_status()
        prices = price_resp.json().get("prices", [])

        eta_by_product: dict[str, int] = {}
        if time_resp.status_code == 200:
            for item in time_resp.json().get("times", []):
                pid = item.get("product_id")
                if pid and item.get("estimate") is not None:
                    eta_by_product[pid] = max(1, int(round(float(item["estimate"]) / 60.0)))

        quotes: list[NormalizedQuote] = []
        for p in prices:
            low = p.get("low_estimate")
            high = p.get("high_estimate")
            if low is None or high is None:
                continue
            mid = round((float(low) + float(high)) / 2.0, 2)
            dur_sec = p.get("duration") or ((req.duration_min or 15) * 60)
            dur_min = max(3, int(round(float(dur_sec) / 60.0)))
            disp = str(p.get("display_name") or "Uber Ride")
            cat = normalize_category(disp)
            quotes.append(
                self.make_quote(
                    req=req,
                    ride_category=cat,
                    ride_name=disp,
                    fare=mid,
                    fare_min=float(low),
                    fare_max=float(high),
                    quote_type="live",
                    estimated_pickup_min=eta_by_product.get(p.get("product_id", ""), None),
                    journey_duration_min=dur_min,
                    data_source="uber_price_estimates_v1.2",
                    disclaimer="Live estimate from Uber Ride Requests API.",
                    ttl_seconds=settings.quote_ttl_seconds,
                )
            )
        return quotes
