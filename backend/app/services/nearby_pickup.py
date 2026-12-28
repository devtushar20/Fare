"""Smart Nearby Pickup engine: recalculates road routes and fetches fresh quotes per alternative."""

from __future__ import annotations

import asyncio
from typing import Any

from sqlalchemy.orm import Session

from app.providers.registry import load_active_tariff_benchmarks
from app.services.comparison import run_comparison
from app.services.location import discover_nearby_localities


async def compare_nearby_pickups(
    db: Session,
    pickup_lat: float,
    pickup_lng: float,
    pickup_name: str,
    dest_lat: float,
    dest_lng: float,
    dest_name: str,
    category: str = "all",
    include_estimates: bool = True,
    max_alternatives: int = 3,
    allow_remote_routing: bool = True,
) -> dict[str, Any]:
    """Compare original pickup vs nearby alternative pickups with freshly computed routes and quotes."""
    # Preload tariffs once before fanning out asyncio.gather (prevents concurrent Session usage)
    tariffs_by_provider = load_active_tariff_benchmarks(db)

    baseline = await run_comparison(
        db=db,
        pickup_lat=pickup_lat,
        pickup_lng=pickup_lng,
        pickup_name=pickup_name,
        dest_lat=dest_lat,
        dest_lng=dest_lng,
        dest_name=dest_name,
        category=category,
        include_estimates=include_estimates,
        allow_remote_routing=allow_remote_routing,
        preloaded_tariffs=tariffs_by_provider,
    )

    orig_cheapest = (baseline["recommendations"].get("cheapest_comparable") or {}).get("fare")
    orig_cat = (baseline["recommendations"].get("cheapest_comparable") or {}).get("ride_category") or category

    nearby_spots = discover_nearby_localities(
        pickup_lat, pickup_lng, radius_km=3.0, limit=max_alternatives + 2
    )
    candidates = [
        spot
        for spot in nearby_spots
        if spot["name"].lower() != pickup_name.lower()
        and spot["name"].lower() != dest_name.lower()
        and spot["walking_distance_m"] >= 150
    ][:max_alternatives]

    alt_comparisons = await asyncio.gather(
        *[
            run_comparison(
                db=db,
                pickup_lat=spot["lat"],
                pickup_lng=spot["lng"],
                pickup_name=spot["name"],
                dest_lat=dest_lat,
                dest_lng=dest_lng,
                dest_name=dest_name,
                category=category,
                include_estimates=include_estimates,
                allow_remote_routing=allow_remote_routing,
                preloaded_tariffs=tariffs_by_provider,
            )
            for spot in candidates
        ]
    )

    alternatives: list[dict[str, Any]] = []
    for spot, alt_res in zip(candidates, alt_comparisons):
        alt_quotes = alt_res["quotes"]
        same_cat = [q for q in alt_quotes if q["ride_category"] == orig_cat and q["fare"] is not None]
        target_quote = min(same_cat, key=lambda x: x["fare"]) if same_cat else (alt_quotes[0] if alt_quotes else None)

        alt_fare = target_quote["fare"] if target_quote else None
        walk_m = spot["walking_distance_m"]
        walk_min = spot["walking_minutes"]
        feeder_cost_inr = 20.0 if walk_m > 1200 else 0.0

        gross_saving = (
            round(orig_cheapest - alt_fare, 2)
            if (orig_cheapest is not None and alt_fare is not None)
            else 0.0
        )
        net_saving = round(gross_saving - feeder_cost_inr, 2)

        alternatives.append(
            {
                "pickup": {
                    "id": spot["id"],
                    "name": spot["name"],
                    "area": spot["area"],
                    "lat": spot["lat"],
                    "lng": spot["lng"],
                },
                "walking_distance_m": walk_m,
                "walking_minutes": walk_min,
                "feeder_cost_estimate_inr": feeder_cost_inr,
                "feeder_note": (
                    f"Includes ₹{int(feeder_cost_inr)} feeder buffer (>1.2 km walk)"
                    if feeder_cost_inr > 0
                    else f"{walk_min} min walk ({walk_m}m)"
                ),
                "routing_available": alt_res["route"]["routing_available"],
                "recalculated_distance_km": alt_res["route"]["distance_km"],
                "recalculated_duration_min": alt_res["route"]["duration_min"],
                "route_source": alt_res["route"]["route_source"],
                "best_comparable_quote": target_quote,
                "gross_saving_inr": gross_saving,
                "net_saving_inr": net_saving,
                "worth_switching": net_saving >= 10.0,
                "fresh_quotes_count": len(alt_quotes),
            }
        )

    alternatives.sort(key=lambda item: item["net_saving_inr"], reverse=True)

    return {
        "original_pickup": {"name": pickup_name, "lat": pickup_lat, "lng": pickup_lng},
        "destination": {"name": dest_name, "lat": dest_lat, "lng": dest_lng},
        "routing_available": baseline["route"]["routing_available"],
        "original_distance_km": baseline["route"]["distance_km"],
        "original_best_fare_inr": orig_cheapest,
        "compared_category": orig_cat,
        "alternatives": alternatives,
    }
