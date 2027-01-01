"""Monetization endpoints: Referral Attribution, Sponsored Ads, and FARE Premium."""

from datetime import datetime, timedelta, timezone
import hmac
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.session import get_db
from app.models.entities import AdCampaign, AnalyticsEvent, ReferralClick, User
from app.schemas.account import ReferralConvertRequest, ReferralTrackRequest
from app.services.auth import get_current_user, get_optional_user, serialize_user

router = APIRouter(prefix="/monetization", tags=["Monetization"])


def require_admin_key(x_admin_key: str = Header(default="")) -> None:
    """Require X-Admin-Key header matching configured ADMIN_API_KEY."""
    configured = get_settings().admin_api_key
    if not configured or not x_admin_key or not hmac.compare_digest(x_admin_key, configured):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin API key is missing or invalid.",
        )


@router.post("/referrals/track", status_code=status.HTTP_201_CREATED)
def track_referral_redirect(
    payload: ReferralTrackRequest,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> dict:
    click_code = f"FR{uuid.uuid4().hex[:10].upper()}"
    click = ReferralClick(
        click_code=click_code,
        user_id=user.id if user else None,
        provider_id=payload.provider_id,
        category=payload.category,
        ride_name=payload.ride_name,
        quoted_fare=payload.quoted_fare,
        quote_type=payload.quote_type,
        platform=payload.platform,
    )
    db.add(click)
    db.add(
        AnalyticsEvent(
            user_id=user.id if user else None,
            event_name="provider_redirect",
            platform=payload.platform,
            properties_json={
                "provider_id": payload.provider_id,
                "category": payload.category,
                "click_code": click_code,
            },
        )
    )
    db.commit()
    return {"click_code": click_code, "tracked": True}


@router.post("/referrals/convert")
def convert_referral_webhook(
    payload: ReferralConvertRequest,
    x_webhook_secret: str = Header(default=""),
    db: Session = Depends(get_db),
) -> dict:
    settings = get_settings()
    if x_webhook_secret != settings.affiliate_webhook_secret:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid webhook secret.")
    click = db.execute(
        select(ReferralClick).where(ReferralClick.click_code == payload.click_code)
    ).scalar_one_or_none()
    if not click:
        raise HTTPException(status_code=404, detail="Referral click not found.")
    click.converted = True
    click.commission_inr = payload.commission_inr
    click.converted_at = datetime.now(timezone.utc)
    db.commit()
    return {"click_code": click.click_code, "converted": True, "commission_inr": click.commission_inr}


@router.get("/referrals/summary")
def referral_summary(
    _: None = Depends(require_admin_key),
    db: Session = Depends(get_db),
) -> dict:
    total_clicks = db.execute(select(func.count(ReferralClick.id))).scalar() or 0
    conversions = db.execute(
        select(func.count(ReferralClick.id)).where(ReferralClick.converted.is_(True))
    ).scalar() or 0
    commission_total = db.execute(select(func.sum(ReferralClick.commission_inr))).scalar() or 0.0
    return {
        "total_clicks": total_clicks,
        "conversions": conversions,
        "conversion_rate": round(conversions / total_clicks, 4) if total_clicks else 0.0,
        "total_commission_inr": round(float(commission_total), 2),
    }


@router.get("/ads/slot")
def get_sponsored_ad_slot(
    city: str = Query(default="mumbai"),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return clearly-labelled sponsored slot for free users; strictly decoupled from ride ranking."""
    if user and user.tier == "premium":
        return {"ad": None, "reason": "ad_free_premium"}

    campaign = db.execute(
        select(AdCampaign).where(AdCampaign.city == city.lower(), AdCampaign.is_active.is_(True)).limit(1)
    ).scalar_one_or_none()
    if not campaign:
        return {"ad": None}

    try:
        campaign.impressions += 1
        db.commit()
    except Exception:
        db.rollback()
    return {
        "ad": {
            "campaign_id": campaign.id,
            "sponsor_name": campaign.sponsor_name,
            "headline": campaign.headline,
            "cta_label": campaign.cta_label,
            "target_url": campaign.target_url,
            "disclosure": "Sponsored",
        }
    }


@router.post("/premium/activate")
def activate_premium(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if not get_settings().enable_demo_premium:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo premium activation is disabled. Paid plans are coming soon.",
        )
    user.tier = "premium"
    user.premium_expires_at = datetime.now(timezone.utc) + timedelta(days=30)
    db.commit()
    db.refresh(user)
    return serialize_user(db, user)
