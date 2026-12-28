"""Provider metadata, integration readiness, and ONDC Beckn webhook endpoints."""

from fastapi import APIRouter, HTTPException, Request, status

from app.providers.registry import get_provider_adapters
from app.services.cache import get_cache

router = APIRouter(prefix="/providers", tags=["Providers"])


@router.get("/status")
async def providers_status() -> dict:
    adapters = get_provider_adapters()
    items = []
    for ad in adapters:
        configured = ad.is_live_configured()
        items.append(
            {
                "provider_id": ad.provider_id,
                "provider_name": ad.provider_name,
                "provider_short": ad.provider_short,
                "live_api_configured": configured,
                "status": "live_connected"
                if configured
                else ("unavailable_bid_model" if ad.provider_id == "indrive" else "partner_access_required"),
            }
        )
    return {"providers": items}


@router.post("/ondc/on_search")
async def ondc_on_search_webhook(request: Request) -> dict:
    """Beckn protocol asynchronous /on_search callback endpoint for ONDC BPPs."""
    try:
        body = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON payload.") from exc
    if not isinstance(body, dict):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Expected JSON object.")
    ctx = body.get("context") or {}
    tx_id = ctx.get("transaction_id")
    message = body.get("message") or {}
    catalog = message.get("catalog") or {}
    bpp_id = ctx.get("bpp_id") or "ondc-seller"

    parsed_items = []
    for prov in catalog.get("providers") or []:
        for item in prov.get("items") or []:
            price = item.get("price") or {}
            value = price.get("value")
            if value is None:
                continue
            desc = item.get("descriptor") or {}
            parsed_items.append(
                {
                    "bpp_id": bpp_id,
                    "name": desc.get("name") or "ONDC Ride",
                    "category": item.get("category_ids", ["auto"])[0] if item.get("category_ids") else "auto",
                    "fare": float(value),
                    "eta_min": 4,
                }
            )
    if tx_id and parsed_items:
        get_cache().set_json(f"ondc_on_search:{tx_id}", parsed_items, ttl_seconds=90)
    return {"message": {"ack": {"status": "ACK"}}}
