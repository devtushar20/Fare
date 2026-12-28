"""Ride comparison and smart nearby pickup endpoints."""

from datetime import timezone
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.rate_limit import limiter
from app.db.session import get_db
from app.models.entities import AnalyticsEvent, ComparisonSnapshot
from app.schemas.core import CompareRequest, NearbyPickupRequest
from app.services.comparison import run_comparison
from app.services.nearby_pickup import compare_nearby_pickups

logger = logging.getLogger("fare.api.compare")
router = APIRouter(prefix="/compare", tags=["Comparison Engine"])


@router.post("")
@limiter.limit("45/minute")
async def compare_rides(
    request: Request,
    payload: CompareRequest,
    db: Session = Depends(get_db),
) -> dict:
    result = await run_comparison(
        db=db,
        pickup_lat=payload.pickup.lat,
        pickup_lng=payload.pickup.lng,
        pickup_name=payload.pickup.name,
        dest_lat=payload.destination.lat,
        dest_lng=payload.destination.lng,
        dest_name=payload.destination.name,
        category=payload.category,
        sort_by=payload.sort_by,
        include_estimates=payload.include_estimates,
        simulate_outage_providers=payload.simulate_outage_providers,
    )

    cheapest = result["recommendations"].get("cheapest_comparable") or {}
    lowest_fare = cheapest.get("fare")

    if payload.save_snapshot and result["route"].get("distance_km") is not None:
        share_code = uuid.uuid4().hex[:10].upper()
        try:
            snapshot = ComparisonSnapshot(
                share_code=share_code,
                pickup_name=payload.pickup.name,
                pickup_lat=payload.pickup.lat,
                pickup_lng=payload.pickup.lng,
                dest_name=payload.destination.name,
                dest_lat=payload.destination.lat,
                dest_lng=payload.destination.lng,
                distance_km=result["route"]["distance_km"],
                duration_min=result["route"]["duration_min"],
                route_source=result["route"]["route_source"],
                lowest_fare_inr=lowest_fare,
                payload_json={
                    "route": {
                        k: v
                        for k, v in result["route"].items()
                        if k != "alternatives"
                    },
                    "recommendations": result["recommendations"],
                    "quotes": result["quotes"][:10],
                    "generated_at": result["summary"]["generated_at"],
                },
            )
            db.add(snapshot)
            db.add(
                AnalyticsEvent(
                    event_name="comparison_completed",
                    platform=payload.platform,
                    properties_json={
                        "category": payload.category,
                        "quote_count": result["summary"]["total_quotes"],
                        "live_count": result["summary"]["live_quote_count"],
                        "distance_km": result["route"]["distance_km"],
                        "route_source": result["route"]["route_source"],
                        "lowest_fare_inr": lowest_fare,
                    },
                )
            )
            db.commit()
            result["share_code"] = share_code
        except Exception as exc:
            db.rollback()
            logger.warning("Snapshot/analytics persistence failed: %s", type(exc).__name__)
            result["share_code"] = None
    else:
        result["share_code"] = None

    return result


@router.post("/nearby-pickups")
@limiter.limit("25/minute")
async def nearby_pickup_comparison(
    request: Request,
    payload: NearbyPickupRequest,
    db: Session = Depends(get_db),
) -> dict:
    result = await compare_nearby_pickups(
        db=db,
        pickup_lat=payload.pickup.lat,
        pickup_lng=payload.pickup.lng,
        pickup_name=payload.pickup.name,
        dest_lat=payload.destination.lat,
        dest_lng=payload.destination.lng,
        dest_name=payload.destination.name,
        category=payload.category,
        include_estimates=payload.include_estimates,
        max_alternatives=payload.max_alternatives,
    )
    try:
        db.add(
            AnalyticsEvent(
                event_name="nearby_pickup_evaluated",
                platform="web",
                properties_json={
                    "alternatives_count": len(result["alternatives"]),
                    "best_net_saving_inr": result["alternatives"][0]["net_saving_inr"] if result["alternatives"] else 0,
                },
            )
        )
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.warning("Nearby-pickup analytics write failed: %s", type(exc).__name__)
    return result


@router.get("/share/{share_code}")
async def get_shared_comparison(share_code: str, db: Session = Depends(get_db)) -> dict:
    snap = db.execute(
        select(ComparisonSnapshot).where(ComparisonSnapshot.share_code == share_code.upper())
    ).scalar_one_or_none()
    if not snap:
        raise HTTPException(status_code=404, detail="Shared comparison snapshot not found.")
    return {
        "share_code": snap.share_code,
        "pickup_name": snap.pickup_name,
        "dest_name": snap.dest_name,
        "distance_km": snap.distance_km,
        "duration_min": snap.duration_min,
        "route_source": snap.route_source,
        "created_at": snap.created_at.replace(tzinfo=timezone.utc).isoformat()
        if snap.created_at.tzinfo is None
        else snap.created_at.isoformat(),
        "snapshot": snap.payload_json,
    }
