"""Provider-independent ride comparison engine with parallel fault-isolated fan-out."""

from __future__ import annotations

import asyncio
from dataclasses import asdict
from datetime import datetime, timezone
import logging
import time
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.providers.base import (
    BaseRideProviderAdapter,
    NormalizedQuote,
    ProviderAdapterResult,
    ProviderQuoteRequest,
)
from app.providers.registry import (
    TariffBenchmark,
    build_estimated_quotes_for_provider,
    get_provider_adapters,
    load_active_tariff_benchmarks,
)
from app.services.routing import compute_route

logger = logging.getLogger("fare.comparison")


async def _run_single_adapter(
    tariffs_by_provider: dict[str, list[TariffBenchmark]],
    adapter: BaseRideProviderAdapter,
    req: ProviderQuoteRequest,
    simulate_outage_ids: set[str] | None = None,
) -> ProviderAdapterResult:
    settings = get_settings()
    t0 = time.perf_counter()
    deep_link = adapter.build_deep_link(req)

    if simulate_outage_ids and adapter.provider_id in simulate_outage_ids:
        return ProviderAdapterResult(
            provider_id=adapter.provider_id,
            provider_name=adapter.provider_name,
            provider_short=adapter.provider_short,
            provider_bg=adapter.provider_bg,
            provider_fg=adapter.provider_fg,
            integration_status="unavailable",
            status_reason=f"{adapter.provider_name} temporarily unavailable (simulated outage).",
            quotes=[],
            deep_link=deep_link,
            latency_ms=int((time.perf_counter() - t0) * 1000),
        )

    if adapter.is_live_configured():
        try:
            quotes = await asyncio.wait_for(
                adapter.fetch_live_quotes(req),
                timeout=settings.provider_timeout_seconds,
            )
            status = "live_connected" if quotes else "unavailable"
            reason = (
                f"Live quotes received from {adapter.provider_name}."
                if quotes
                else f"{adapter.provider_name} returned no live vehicles for this route."
            )
            return ProviderAdapterResult(
                provider_id=adapter.provider_id,
                provider_name=adapter.provider_name,
                provider_short=adapter.provider_short,
                provider_bg=adapter.provider_bg,
                provider_fg=adapter.provider_fg,
                integration_status=status,
                status_reason=reason,
                quotes=quotes,
                deep_link=deep_link,
                latency_ms=int((time.perf_counter() - t0) * 1000),
            )
        except asyncio.TimeoutError:
            logger.warning("Provider adapter timeout provider=%s", adapter.provider_id)
            return ProviderAdapterResult(
                provider_id=adapter.provider_id,
                provider_name=adapter.provider_name,
                provider_short=adapter.provider_short,
                provider_bg=adapter.provider_bg,
                provider_fg=adapter.provider_fg,
                integration_status="timeout",
                status_reason=f"{adapter.provider_name} timed out after {settings.provider_timeout_seconds}s.",
                quotes=[],
                deep_link=deep_link,
                latency_ms=int((time.perf_counter() - t0) * 1000),
            )
        except Exception as exc:
            logger.warning("Provider adapter failed provider=%s err=%s", adapter.provider_id, type(exc).__name__)
            return ProviderAdapterResult(
                provider_id=adapter.provider_id,
                provider_name=adapter.provider_name,
                provider_short=adapter.provider_short,
                provider_bg=adapter.provider_bg,
                provider_fg=adapter.provider_fg,
                integration_status="error",
                status_reason=f"{adapter.provider_name} API error: {type(exc).__name__}",
                quotes=[],
                deep_link=deep_link,
                latency_ms=int((time.perf_counter() - t0) * 1000),
            )

    # Not live-configured: strictly report partner_access_required / unavailable.
    if req.include_estimates and settings.enable_tariff_estimates and req.distance_km is not None:
        est_quotes = build_estimated_quotes_for_provider(
            tariffs_by_provider, adapter, req, settings.quote_ttl_seconds
        )
    else:
        est_quotes = []

    if adapter.provider_id == "indrive":
        reason = "inDrive operates peer-to-peer fare bidding with no public live quote API. Deep link available."
        status_label: Any = "unavailable"
    elif req.include_estimates and settings.enable_tariff_estimates and req.distance_km is None:
        reason = f"{adapter.provider_name} live API unconfigured and road routing is unavailable for distance estimates."
        status_label = "partner_access_required"
    else:
        reason = f"{adapter.provider_name} official live API partner credentials not configured."
        status_label = "partner_access_required"

    return ProviderAdapterResult(
        provider_id=adapter.provider_id,
        provider_name=adapter.provider_name,
        provider_short=adapter.provider_short,
        provider_bg=adapter.provider_bg,
        provider_fg=adapter.provider_fg,
        integration_status=status_label,
        status_reason=reason,
        quotes=est_quotes,
        deep_link=deep_link,
        latency_ms=int((time.perf_counter() - t0) * 1000),
    )


def _serialize_quote(q: NormalizedQuote, category_cheapest: dict[str, float]) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    is_fresh = q.expires_at > now
    cheapest_in_cat = category_cheapest.get(q.ride_category)
    diff = round(q.fare - cheapest_in_cat, 2) if (q.fare is not None and cheapest_in_cat is not None) else None
    d = asdict(q)
    d["quote_timestamp"] = q.quote_timestamp.isoformat()
    d["expires_at"] = q.expires_at.isoformat()
    d["is_fresh"] = is_fresh
    d["price_diff_from_category_cheapest"] = diff
    d["is_cheapest_in_category"] = (diff == 0.0) if diff is not None else False
    return d


def _build_recommendations(
    quotes: list[NormalizedQuote],
    category_filter: str | None = None,
) -> dict[str, Any]:
    pool = [
        q
        for q in quotes
        if q.fare is not None
        and q.availability == "available"
        and (not category_filter or category_filter == "all" or q.ride_category == category_filter)
    ]
    if not pool:
        return {
            "cheapest_comparable": None,
            "fastest_pickup": None,
            "shortest_journey": None,
            "best_value": None,
            "category_benchmarks": {},
        }

    category_benchmarks: dict[str, dict[str, Any]] = {}
    for q in quotes:
        if q.fare is None:
            continue
        cat = q.ride_category
        entry = category_benchmarks.setdefault(
            cat,
            {
                "category": cat,
                "option_count": 0,
                "cheapest_fare": q.fare,
                "highest_fare": q.fare,
                "cheapest_ride": q.ride_name,
                "highest_ride": q.ride_name,
                "potential_saving_inr": 0.0,
            },
        )
        entry["option_count"] += 1
        if q.fare < entry["cheapest_fare"]:
            entry["cheapest_fare"] = q.fare
            entry["cheapest_ride"] = q.ride_name
        if q.fare > entry["highest_fare"]:
            entry["highest_fare"] = q.fare
            entry["highest_ride"] = q.ride_name
        entry["potential_saving_inr"] = round(entry["highest_fare"] - entry["cheapest_fare"], 2)

    cheapest = min(pool, key=lambda x: x.fare or 999999)
    cat_bench = category_benchmarks.get(cheapest.ride_category, {})
    same_cat_saving = cat_bench.get("potential_saving_inr", 0.0)
    same_cat_highest_ride = cat_bench.get("highest_ride")

    with_eta = [q for q in pool if q.estimated_pickup_min is not None]
    fastest = min(with_eta, key=lambda x: (x.estimated_pickup_min or 999, x.fare or 999999)) if with_eta else cheapest

    with_dur = [q for q in pool if q.journey_duration_min is not None]
    shortest = min(with_dur, key=lambda x: (x.journey_duration_min or 999, x.fare or 999999)) if with_dur else cheapest

    max_fare = max(q.fare or 1.0 for q in pool) or 1.0
    max_eta = max((q.estimated_pickup_min or 5) for q in pool) or 1
    max_dur = max((q.journey_duration_min or 15) for q in pool) or 1

    def value_score(q: NormalizedQuote) -> float:
        f_norm = (q.fare or max_fare) / max_fare
        e_norm = (q.estimated_pickup_min or max_eta) / max_eta
        d_norm = (q.journey_duration_min or max_dur) / max_dur
        return 0.55 * f_norm + 0.25 * e_norm + 0.20 * d_norm

    best_value = min(pool, key=value_score)

    def _summary(q: NormalizedQuote, reason: str, saving: float = 0.0, vs_ride: str | None = None) -> dict[str, Any]:
        return {
            "quote_id": q.quote_id,
            "provider_id": q.provider_id,
            "provider_name": q.provider_name,
            "ride_category": q.ride_category,
            "ride_name": q.ride_name,
            "fare": q.fare,
            "currency": q.currency,
            "quote_type": q.quote_type,
            "is_live": q.is_live,
            "estimated_pickup_min": q.estimated_pickup_min,
            "journey_duration_min": q.journey_duration_min,
            "potential_saving_inr": saving,
            "compared_against": vs_ride,
            "reason": reason,
        }

    return {
        "cheapest_comparable": _summary(
            cheapest,
            (
                f"Save ₹{int(round(same_cat_saving))} vs {same_cat_highest_ride} in {cheapest.ride_category}"
                if same_cat_saving > 0
                else f"Lowest fare option in {cheapest.ride_category}"
            ),
            saving=same_cat_saving,
            vs_ride=same_cat_highest_ride,
        ),
        "fastest_pickup": _summary(
            fastest,
            f"Fastest pickup in ~{fastest.estimated_pickup_min or 'N/A'} min",
        ),
        "shortest_journey": _summary(
            shortest,
            f"Shortest ride time (~{shortest.journey_duration_min or 'N/A'} min)",
        ),
        "best_value": _summary(
            best_value,
            "Balanced score across price (55%), pickup ETA (25%), and journey time (20%)",
        ),
        "category_benchmarks": category_benchmarks,
    }


async def run_comparison(
    db: Session,
    pickup_lat: float,
    pickup_lng: float,
    pickup_name: str,
    dest_lat: float,
    dest_lng: float,
    dest_name: str,
    category: str = "all",
    sort_by: str = "price_asc",
    include_estimates: bool = True,
    simulate_outage_providers: list[str] | None = None,
    allow_remote_routing: bool = True,
    preloaded_tariffs: dict[str, list[TariffBenchmark]] | None = None,
) -> dict[str, Any]:
    """Execute real road route calculation + parallel provider fan-out + normalized comparison."""
    tariffs_by_provider = (
        preloaded_tariffs if preloaded_tariffs is not None else load_active_tariff_benchmarks(db)
    )

    route = await compute_route(
        pickup_lat, pickup_lng, dest_lat, dest_lng, allow_remote=allow_remote_routing
    )
    req = ProviderQuoteRequest(
        pickup_lat=pickup_lat,
        pickup_lng=pickup_lng,
        pickup_name=pickup_name,
        dest_lat=dest_lat,
        dest_lng=dest_lng,
        dest_name=dest_name,
        distance_km=route["distance_km"],
        duration_min=route["duration_min"],
        include_estimates=include_estimates,
    )

    adapters = get_provider_adapters()
    outage_set = (
        {p.lower().strip() for p in (simulate_outage_providers or []) if p}
        if get_settings().enable_outage_simulation
        else set()
    )
    adapter_results = await asyncio.gather(
        *[_run_single_adapter(tariffs_by_provider, adapter, req, outage_set) for adapter in adapters]
    )

    all_quotes: list[NormalizedQuote] = []
    provider_statuses: list[dict[str, Any]] = []
    for res in adapter_results:
        all_quotes.extend(res.quotes)
        provider_statuses.append(
            {
                "provider_id": res.provider_id,
                "provider_name": res.provider_name,
                "provider_short": res.provider_short,
                "provider_bg": res.provider_bg,
                "provider_fg": res.provider_fg,
                "integration_status": res.integration_status,
                "status_reason": res.status_reason,
                "quote_count": len(res.quotes),
                "has_live_quotes": any(q.is_live for q in res.quotes),
                "latency_ms": res.latency_ms,
                "deep_link": asdict(res.deep_link) if res.deep_link else None,
            }
        )

    category_cheapest: dict[str, float] = {}
    for q in all_quotes:
        if q.fare is None:
            continue
        if q.ride_category not in category_cheapest or q.fare < category_cheapest[q.ride_category]:
            category_cheapest[q.ride_category] = q.fare

    cat_filter = (category or "all").lower()
    filtered = [
        q for q in all_quotes if cat_filter == "all" or q.ride_category == cat_filter
    ]

    if sort_by == "pickup_asc":
        filtered.sort(key=lambda x: (x.estimated_pickup_min if x.estimated_pickup_min is not None else 999, x.fare or 999999))
    elif sort_by == "duration_asc":
        filtered.sort(key=lambda x: (x.journey_duration_min if x.journey_duration_min is not None else 999, x.fare or 999999))
    elif sort_by == "provider_asc":
        filtered.sort(key=lambda x: (x.provider_name, x.fare or 999999))
    else:
        filtered.sort(key=lambda x: (x.fare if x.fare is not None else 999999, x.estimated_pickup_min or 999))

    recs = _build_recommendations(all_quotes, cat_filter)
    category_counts: dict[str, int] = {"all": len(all_quotes)}
    for q in all_quotes:
        category_counts[q.ride_category] = category_counts.get(q.ride_category, 0) + 1

    live_count = sum(1 for q in all_quotes if q.is_live)
    estimated_count = sum(1 for q in all_quotes if q.quote_type == "estimated")
    unavailable_providers = [p["provider_name"] for p in provider_statuses if p["quote_count"] == 0]

    notice = (
        "Live partner quotes are marked LIVE. Indicative tariff benchmarks are marked ESTIMATE — verify final fare inside the provider app before confirming."
    )
    if not route.get("routing_available"):
        notice = (
            "Road routing service is currently unavailable, so road distance and distance-based tariff estimates are withheld. Live provider checks and direct app links remain active."
        )

    return {
        "route": {
            "pickup": {"name": pickup_name, "lat": pickup_lat, "lng": pickup_lng},
            "destination": {"name": dest_name, "lat": dest_lat, "lng": dest_lng},
            "routing_available": route["routing_available"],
            "route_source": route["route_source"],
            "status_message": route.get("status_message"),
            "distance_km": route["distance_km"],
            "duration_min": route["duration_min"],
            "summary": route.get("summary"),
            "geometry": route.get("geometry"),
            "polyline": route["polyline"],
            "alternatives": route.get("alternatives", []),
        },
        "summary": {
            "total_quotes": len(all_quotes),
            "live_quote_count": live_count,
            "estimated_quote_count": estimated_count,
            "unavailable_providers": unavailable_providers,
            "quote_ttl_seconds": get_settings().quote_ttl_seconds,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "category_counts": category_counts,
            "transparency_notice": notice,
        },
        "recommendations": recs,
        "quotes": [_serialize_quote(q, category_cheapest) for q in filtered],
        "provider_statuses": provider_statuses,
    }
