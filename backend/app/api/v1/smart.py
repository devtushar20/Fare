"""Smart features: Fare Alerts, Price Trends, and Push Device Registration (FCM/APNs)."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import ComparisonSnapshot, FareAlert, PushDevice, User
from app.schemas.account import FareAlertCreate, PushDeviceRegister
from app.services.auth import get_current_user
from app.services.comparison import run_comparison

router = APIRouter(prefix="/smart", tags=["Smart Features"])


def _serialize_alert(al: FareAlert) -> dict:
    return {
        "id": al.id,
        "route_label": al.route_label,
        "pickup_name": al.pickup_name,
        "dest_name": al.dest_name,
        "category": al.category,
        "target_max_fare_inr": al.target_max_fare_inr,
        "is_active": al.is_active,
        "last_observed_fare_inr": al.last_observed_fare_inr,
        "last_triggered_at": al.last_triggered_at.isoformat() if al.last_triggered_at else None,
    }


@router.get("/alerts")
def list_fare_alerts(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.execute(
        select(FareAlert).where(FareAlert.user_id == user.id).order_by(FareAlert.created_at.desc())
    ).scalars().all()
    return {"alerts": [_serialize_alert(r) for r in rows]}


@router.post("/alerts", status_code=status.HTTP_201_CREATED)
def create_fare_alert(
    payload: FareAlertCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    existing = db.execute(
        select(FareAlert.id).where(FareAlert.user_id == user.id, FareAlert.is_active.is_(True))
    ).scalars().all()
    if user.tier != "premium" and len(existing) >= 2:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Free tier allows up to 2 active fare alerts. Upgrade to FARE Premium for unlimited alerts.",
        )
    alert = FareAlert(
        user_id=user.id,
        route_label=payload.route_label,
        pickup_name=payload.pickup_name,
        pickup_lat=payload.pickup_lat,
        pickup_lng=payload.pickup_lng,
        dest_name=payload.dest_name,
        dest_lat=payload.dest_lat,
        dest_lng=payload.dest_lng,
        category=payload.category,
        target_max_fare_inr=payload.target_max_fare_inr,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return _serialize_alert(alert)


@router.post("/alerts/evaluate")
async def evaluate_user_alerts(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    alerts = db.execute(
        select(FareAlert).where(FareAlert.user_id == user.id, FareAlert.is_active.is_(True))
    ).scalars().all()
    triggered: list[dict] = []
    for al in alerts:
        res = await run_comparison(
            db=db,
            pickup_lat=al.pickup_lat,
            pickup_lng=al.pickup_lng,
            pickup_name=al.pickup_name,
            dest_lat=al.dest_lat,
            dest_lng=al.dest_lng,
            dest_name=al.dest_name,
            category=al.category,
            include_estimates=True,
            allow_remote_routing=False,
        )
        quotes = res["quotes"]
        min_fare = min((q["fare"] for q in quotes if q["fare"] is not None), default=None)
        al.last_observed_fare_inr = min_fare
        if min_fare is not None and min_fare <= al.target_max_fare_inr:
            al.last_triggered_at = datetime.now(timezone.utc)
            triggered.append(
                {
                    "alert_id": al.id,
                    "route_label": al.route_label,
                    "observed_fare_inr": min_fare,
                    "target_max_fare_inr": al.target_max_fare_inr,
                }
            )
    db.commit()
    return {"checked": len(alerts), "triggered": triggered}


@router.delete("/alerts/{alert_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_fare_alert(
    alert_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    al = db.execute(
        select(FareAlert).where(FareAlert.id == alert_id, FareAlert.user_id == user.id)
    ).scalar_one_or_none()
    if not al:
        raise HTTPException(status_code=404, detail="Fare alert not found.")
    db.delete(al)
    db.commit()


@router.get("/price-trends")
def get_price_trends(
    pickup_name: str = Query(..., min_length=1),
    dest_name: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
) -> dict:
    rows = db.execute(
        select(ComparisonSnapshot)
        .where(
            ComparisonSnapshot.pickup_name == pickup_name,
            ComparisonSnapshot.dest_name == dest_name,
        )
        .order_by(ComparisonSnapshot.created_at.desc())
        .limit(30)
    ).scalars().all()

    fares = [r.lowest_fare_inr for r in rows if r.lowest_fare_inr is not None]
    points = [
        {
            "timestamp": r.created_at.isoformat(),
            "lowest_fare_inr": r.lowest_fare_inr,
            "route_source": r.route_source,
        }
        for r in reversed(rows)
    ]
    return {
        "pickup_name": pickup_name,
        "dest_name": dest_name,
        "sample_count": len(fares),
        "min_fare_inr": min(fares) if fares else None,
        "avg_fare_inr": round(sum(fares) / len(fares), 2) if fares else None,
        "max_fare_inr": max(fares) if fares else None,
        "points": points,
    }


@router.post("/devices/register", status_code=status.HTTP_201_CREATED)
def register_push_device(
    payload: PushDeviceRegister,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    existing = db.execute(
        select(PushDevice).where(
            PushDevice.platform == payload.platform,
            PushDevice.device_token == payload.device_token,
        )
    ).scalar_one_or_none()
    if existing:
        existing.user_id = user.id
        existing.is_active = True
    else:
        db.add(PushDevice(user_id=user.id, platform=payload.platform, device_token=payload.device_token))
    db.commit()
    return {"registered": True, "platform": payload.platform}
