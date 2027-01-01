"""Privacy-conscious product analytics ingestion and startup KPI reporting."""

from fastapi import APIRouter, Depends, Request, status
import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.monetization import require_admin_key
from app.config import get_settings
from app.core.rate_limit import limiter
from app.db.session import get_db
from app.models.entities import AnalyticsEvent, ComparisonSnapshot, ReferralClick, User
from app.schemas.account import AnalyticsEventCreate
from app.services.auth import get_optional_user

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.post("/events", status_code=status.HTTP_202_ACCEPTED)
@limiter.limit("60/minute")
async def ingest_event(
    request: Request,
    payload: AnalyticsEventCreate,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        ev = AnalyticsEvent(
            user_id=user.id if user else None,
            session_id=payload.session_id,
            event_name=payload.event_name,
            platform=payload.platform,
            properties_json=payload.properties,
        )
        db.add(ev)
        db.commit()
    except Exception:
        db.rollback()

    settings = get_settings()
    if settings.posthog_api_key:
        try:
            async with httpx.AsyncClient(timeout=1.5) as client:
                await client.post(
                    f"{settings.posthog_host.rstrip('/')}/capture/",
                    json={
                        "api_key": settings.posthog_api_key,
                        "event": payload.event_name,
                        "distinct_id": user.id if user else (payload.session_id or "anonymous"),
                        "properties": {**payload.properties, "platform": payload.platform},
                    },
                )
        except Exception:
            pass

    return {"accepted": True}


@router.get("/kpis")
def get_kpi_summary(
    _: None = Depends(require_admin_key),
    db: Session = Depends(get_db),
) -> dict:
    comparisons = db.execute(select(func.count(ComparisonSnapshot.id))).scalar() or 0
    redirects = db.execute(select(func.count(ReferralClick.id))).scalar() or 0
    commission = db.execute(select(func.sum(ReferralClick.commission_inr))).scalar() or 0.0
    events_total = db.execute(select(func.count(AnalyticsEvent.id))).scalar() or 0
    return {
        "completed_comparisons": comparisons,
        "provider_redirects": redirects,
        "redirect_rate": round(redirects / comparisons, 4) if comparisons else 0.0,
        "affiliate_commission_inr": round(float(commission), 2),
        "total_events_recorded": events_total,
    }
