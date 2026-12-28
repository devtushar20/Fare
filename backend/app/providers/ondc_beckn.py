"""ONDC / Beckn Mobility BAP Adapter (Namma Yatri, Yatri Sathi & ONDC Sellers)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import uuid

import httpx

from app.config import get_settings
from app.providers.base import (
    BaseRideProviderAdapter,
    DeepLinkPayload,
    NormalizedQuote,
    ProviderQuoteRequest,
    normalize_category,
)
from app.services.cache import get_cache


class OndcBecknAdapter(BaseRideProviderAdapter):
    provider_id = "ondc"
    provider_name = "ONDC Mobility"
    provider_short = "ON"
    provider_bg = "#0EA5E9"
    provider_fg = "#FFFFFF"
    android_store_url = "https://play.google.com/store/apps/details?id=in.juspay.nammayatri"
    ios_store_url = "https://apps.apple.com/in/app/namma-yatri/id1667452010"

    def is_live_configured(self) -> bool:
        settings = get_settings()
        return bool(
            settings.ondc_enabled
            and settings.ondc_subscriber_id
            and settings.ondc_signing_private_key
            and settings.ondc_gateway_url
        )

    def build_deep_link(self, req: ProviderQuoteRequest, ride_category: str | None = None) -> DeepLinkPayload:
        return DeepLinkPayload(
            app_uri=f"nammayatri://search?pickup={req.pickup_lat:.6f},{req.pickup_lng:.6f}&drop={req.dest_lat:.6f},{req.dest_lng:.6f}",
            universal_link="https://nammayatri.in/",
            web_fallback="https://ondc.org/",
            android_store_url=self.android_store_url,
            ios_store_url=self.ios_store_url,
            supports_prefilled_coords=True,
            handoff_note="ONDC Beckn open-network mobility booking via compatible ONDC buyer flow or partner app.",
        )

    def build_beckn_search_payload(self, req: ProviderQuoteRequest, transaction_id: str, message_id: str) -> dict:
        settings = get_settings()
        return {
            "context": {
                "domain": "ONDC:TRV10",
                "action": "search",
                "country": "IND",
                "city": "std:022",  # Mumbai STD code
                "core_version": "2.0.0",
                "bap_id": settings.ondc_subscriber_id or "fare-bap.example.in",
                "bap_uri": f"{settings.public_base_url.rstrip('/')}{settings.api_prefix}/providers/ondc",
                "transaction_id": transaction_id,
                "message_id": message_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "ttl": "PT30S",
            },
            "message": {
                "intent": {
                    "fulfillment": {
                        "stops": [
                            {"type": "START", "location": {"gps": f"{req.pickup_lat:.6f},{req.pickup_lng:.6f}"}},
                            {"type": "END", "location": {"gps": f"{req.dest_lat:.6f},{req.dest_lng:.6f}"}},
                        ]
                    }
                }
            },
        }

    async def fetch_live_quotes(self, req: ProviderQuoteRequest) -> list[NormalizedQuote]:
        settings = get_settings()
        if not self.is_live_configured():
            return []

        transaction_id = uuid.uuid4().hex
        message_id = uuid.uuid4().hex
        payload = self.build_beckn_search_payload(req, transaction_id, message_id)
        gateway_url = f"{settings.ondc_gateway_url.rstrip('/')}/search"

        async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds) as client:
            resp = await client.post(gateway_url, json=payload)
            resp.raise_for_status()

        # Wait briefly for asynchronous /on_search webhook callback stored in shared cache
        cache = get_cache()
        for _ in range(10):
            callback_items = cache.get_json(f"ondc_on_search:{transaction_id}")
            if callback_items:
                quotes: list[NormalizedQuote] = []
                for item in callback_items:
                    cat = normalize_category(str(item.get("category") or "auto"))
                    fare = item.get("fare")
                    if fare is None:
                        continue
                    quotes.append(
                        self.make_quote(
                            req=req,
                            ride_category=cat,
                            ride_name=str(item.get("name") or f"ONDC {cat.title()}"),
                            fare=float(fare),
                            quote_type="live",
                            estimated_pickup_min=item.get("eta_min"),
                            journey_duration_min=req.duration_min,
                            data_source=f"ondc_beckn:{item.get('bpp_id', 'seller')}",
                            disclaimer="Live quote received via ONDC Beckn Mobility Network.",
                            ttl_seconds=settings.quote_ttl_seconds,
                        )
                    )
                return quotes
            await asyncio.sleep(0.25)
        return []
