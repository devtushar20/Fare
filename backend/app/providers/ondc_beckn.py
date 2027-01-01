"""ONDC / Beckn Mobility BAP Adapter (Namma Yatri, Yatri Sathi & ONDC Sellers)."""

from __future__ import annotations

import asyncio
import base64
from datetime import datetime, timezone
import hashlib
import re
import time
import uuid

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import HTTPException, status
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

_AUTH_PARAM_RE = re.compile(r'(\w+)="([^"]*)"')


def _parse_beckn_auth_header(header_value: str) -> dict[str, str]:
    """Parse a Beckn Signature Authorization header into key-value parameters."""
    raw = (header_value or "").strip()
    if not raw.lower().startswith("signature "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid ONDC Signature Authorization header.",
        )
    params = dict(_AUTH_PARAM_RE.findall(raw[len("Signature ") :]))
    required = ("keyId", "created", "expires", "headers", "signature")
    if any(not params.get(k) for k in required):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incomplete ONDC Signature Authorization parameters.",
        )
    algo = params.get("algorithm", "ed25519").lower()
    if algo != "ed25519":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unsupported ONDC signature algorithm.",
        )
    headers_spec = params["headers"]
    if "(created)" not in headers_spec or "(expires)" not in headers_spec or "digest" not in headers_spec:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="ONDC signature headers must cover (created), (expires), and digest.",
        )
    return params


def _load_ed25519_public_key(signing_public_key_b64: str) -> Ed25519PublicKey:
    """Decode an ONDC base64 Ed25519 public key (raw 32-byte or DER SPKI)."""
    raw_bytes = base64.b64decode(signing_public_key_b64, validate=True)
    if len(raw_bytes) == 32:
        return Ed25519PublicKey.from_public_bytes(raw_bytes)
    loaded = serialization.load_der_public_key(raw_bytes)
    if not isinstance(loaded, Ed25519PublicKey):
        raise ValueError("Registry key is not Ed25519")
    return loaded


async def _lookup_ondc_public_key(
    subscriber_id: str,
    unique_key_id: str,
    domain: str | None = None,
) -> Ed25519PublicKey:
    """Fetch and decode the sender's Ed25519 signing_public_key from the ONDC registry."""
    settings = get_settings()
    lookup_payload: dict[str, str] = {
        "country": "IND",
        "subscriber_id": subscriber_id,
        "ukId": unique_key_id,
    }
    if domain:
        lookup_payload["domain"] = domain

    try:
        async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds) as client:
            resp = await client.post(settings.ondc_registry_url, json=lookup_payload)
            resp.raise_for_status()
            entries = resp.json()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="ONDC registry lookup failed.",
        ) from exc

    if not isinstance(entries, list):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid ONDC registry lookup response.",
        )

    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if entry.get("subscriber_id") != subscriber_id:
            continue
        entry_ukid = entry.get("ukId") or entry.get("unique_key_id")
        if entry_ukid != unique_key_id:
            continue
        entry_status = entry.get("status")
        if entry_status and entry_status != "SUBSCRIBED":
            continue
        pub_b64 = entry.get("signing_public_key")
        if pub_b64:
            try:
                return _load_ed25519_public_key(str(pub_b64))
            except Exception as exc:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid ONDC registry public key.",
                ) from exc

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="ONDC subscriber key not found in registry.",
    )


async def verify_beckn_signature(
    authorization_header: str,
    raw_body: bytes,
    bpp_id: str | None,
    domain: str | None = None,
) -> None:
    """Verify incoming ONDC Beckn Authorization signature against the ONDC registry."""
    params = _parse_beckn_auth_header(authorization_header)
    key_parts = params["keyId"].split("|")
    if len(key_parts) != 3 or not all(key_parts) or key_parts[2].lower() != "ed25519":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid ONDC keyId format.",
        )
    subscriber_id, unique_key_id, _ = key_parts

    if not bpp_id or subscriber_id != bpp_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ONDC keyId subscriber_id does not match context.bpp_id.",
        )

    try:
        created = int(params["created"])
        expires = int(params["expires"])
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid ONDC signature timestamps.",
        ) from exc

    now = int(time.time())
    if expires <= created or expires < now or created > now + 30:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="ONDC signature is expired or not yet valid.",
        )

    digest_b64 = base64.b64encode(hashlib.blake2b(raw_body, digest_size=64).digest()).decode("ascii")
    signing_string = (
        f"(created): {created}\n"
        f"(expires): {expires}\n"
        f"digest: BLAKE-512={digest_b64}"
    ).encode("utf-8")

    try:
        sig_bytes = base64.b64decode(params["signature"], validate=True)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed ONDC signature encoding.",
        ) from exc

    public_key = await _lookup_ondc_public_key(subscriber_id, unique_key_id, domain=domain)
    try:
        public_key.verify(sig_bytes, signing_string)
    except InvalidSignature as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="ONDC signature verification failed.",
        ) from exc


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
