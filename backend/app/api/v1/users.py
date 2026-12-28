"""User profile, DPDP Act 2023 privacy/consent controls, saved places, favourite routes, and history."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import FavouriteRoute, SavedPlace, SearchHistory, User, UserConsent
from app.schemas.account import (
    ConsentsUpdateRequest,
    FavouriteRouteCreate,
    ProfileUpdateRequest,
    SavedPlaceCreate,
    SearchHistoryCreate,
)
from app.services.auth import get_current_user, serialize_user

router = APIRouter(prefix="/users/me", tags=["User & Personalization"])


@router.get("")
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return serialize_user(db, user)


@router.patch("")
def update_profile(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.phone_e164 is not None:
        user.phone_e164 = payload.phone_e164
    if payload.preferred_currency is not None:
        user.preferred_currency = payload.preferred_currency
    if payload.preferred_category is not None:
        user.preferred_category = payload.preferred_category
    if payload.notifications_enabled is not None:
        user.notifications_enabled = payload.notifications_enabled
    db.commit()
    db.refresh(user)
    return serialize_user(db, user)


@router.put("/consents")
def update_user_consents(
    payload: ConsentsUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    allowed = {"location_search", "history_retention", "analytics", "marketing"}
    for key, granted in payload.consents.items():
        if key not in allowed:
            continue
        existing = db.execute(
            select(UserConsent).where(UserConsent.user_id == user.id, UserConsent.consent_type == key)
        ).scalar_one_or_none()
        if existing:
            existing.granted = bool(granted)
        else:
            db.add(UserConsent(user_id=user.id, consent_type=key, granted=bool(granted)))
    # If history_retention consent withdrawn, purge stored search history per DPDP Act 6(4)
    if payload.consents.get("history_retention") is False:
        db.execute(delete(SearchHistory).where(SearchHistory.user_id == user.id))
    db.commit()
    return serialize_user(db, user)


@router.get("/export")
def export_personal_data(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    places = db.execute(select(SavedPlace).where(SavedPlace.user_id == user.id)).scalars().all()
    routes = db.execute(select(FavouriteRoute).where(FavouriteRoute.user_id == user.id)).scalars().all()
    history = db.execute(select(SearchHistory).where(SearchHistory.user_id == user.id)).scalars().all()
    return {
        "profile": serialize_user(db, user),
        "saved_places": [
            {"label": p.label, "kind": p.place_kind, "name": p.name, "area": p.area, "lat": p.latitude, "lng": p.longitude}
            for p in places
        ],
        "favourite_routes": [
            {"label": r.label, "pickup": r.pickup_name, "destination": r.dest_name}
            for r in routes
        ],
        "search_history": [
            {
                "pickup": h.pickup_name,
                "destination": h.dest_name,
                "distance_km": h.distance_km,
                "searched_at": h.searched_at.isoformat(),
            }
            for h in history
        ],
    }


@router.delete("")
def delete_my_account(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    db.delete(user)
    db.commit()
    return {"deleted": True}


# Saved Places (Home, Work, Custom)
@router.get("/saved-places")
def list_saved_places(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.execute(
        select(SavedPlace).where(SavedPlace.user_id == user.id).order_by(SavedPlace.created_at.desc())
    ).scalars().all()
    return {
        "places": [
            {
                "id": r.id,
                "label": r.label,
                "place_kind": r.place_kind,
                "name": r.name,
                "area": r.area,
                "lat": r.latitude,
                "lng": r.longitude,
            }
            for r in rows
        ]
    }


@router.post("/saved-places", status_code=status.HTTP_201_CREATED)
def create_saved_place(
    payload: SavedPlaceCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    # Replace existing home/work slot cleanly
    if payload.place_kind in ("home", "work"):
        db.execute(
            delete(SavedPlace).where(SavedPlace.user_id == user.id, SavedPlace.place_kind == payload.place_kind)
        )
    row = SavedPlace(
        user_id=user.id,
        label=payload.label,
        place_kind=payload.place_kind,
        name=payload.name,
        area=payload.area,
        latitude=payload.lat,
        longitude=payload.lng,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "label": row.label,
        "place_kind": row.place_kind,
        "name": row.name,
        "area": row.area,
        "lat": row.latitude,
        "lng": row.longitude,
    }


@router.delete("/saved-places/{place_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_saved_place(
    place_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    row = db.execute(
        select(SavedPlace).where(SavedPlace.id == place_id, SavedPlace.user_id == user.id)
    ).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Saved place not found.")
    db.delete(row)
    db.commit()


# Favourite Routes (Free users up to 3; Premium unlimited)
@router.get("/favourite-routes")
def list_favourite_routes(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.execute(
        select(FavouriteRoute).where(FavouriteRoute.user_id == user.id).order_by(FavouriteRoute.created_at.desc())
    ).scalars().all()
    return {
        "routes": [
            {
                "id": r.id,
                "label": r.label,
                "pickup": {
                    "id": f"fav-p-{r.id}",
                    "name": r.pickup_name,
                    "area": r.pickup_area,
                    "lat": r.pickup_lat,
                    "lng": r.pickup_lng,
                },
                "destination": {
                    "id": f"fav-d-{r.id}",
                    "name": r.dest_name,
                    "area": r.dest_area,
                    "lat": r.dest_lat,
                    "lng": r.dest_lng,
                },
            }
            for r in rows
        ]
    }


@router.post("/favourite-routes", status_code=status.HTTP_201_CREATED)
def create_favourite_route(
    payload: FavouriteRouteCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    existing_count = len(
        db.execute(select(FavouriteRoute.id).where(FavouriteRoute.user_id == user.id)).scalars().all()
    )
    if user.tier != "premium" and existing_count >= 3:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Free tier supports up to 3 favourite routes. Upgrade to FARE Premium for unlimited routes.",
        )
    row = FavouriteRoute(
        user_id=user.id,
        label=payload.label,
        pickup_name=payload.pickup.name,
        pickup_area=payload.pickup.area,
        pickup_lat=payload.pickup.lat,
        pickup_lng=payload.pickup.lng,
        dest_name=payload.destination.name,
        dest_area=payload.destination.area,
        dest_lat=payload.destination.lat,
        dest_lng=payload.destination.lng,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "label": row.label,
        "pickup": {
            "id": f"fav-p-{row.id}",
            "name": row.pickup_name,
            "area": row.pickup_area,
            "lat": row.pickup_lat,
            "lng": row.pickup_lng,
        },
        "destination": {
            "id": f"fav-d-{row.id}",
            "name": row.dest_name,
            "area": row.dest_area,
            "lat": row.dest_lat,
            "lng": row.dest_lng,
        },
    }


@router.delete("/favourite-routes/{route_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_favourite_route(
    route_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    row = db.execute(
        select(FavouriteRoute).where(FavouriteRoute.id == route_id, FavouriteRoute.user_id == user.id)
    ).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Favourite route not found.")
    db.delete(row)
    db.commit()


# Search History (Consent-Gated)
@router.get("/history")
def list_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    rows = db.execute(
        select(SearchHistory)
        .where(SearchHistory.user_id == user.id)
        .order_by(SearchHistory.searched_at.desc())
        .limit(20)
    ).scalars().all()
    return {
        "history": [
            {
                "id": r.id,
                "pickup": {
                    "id": f"hp-{r.id}",
                    "name": r.pickup_name,
                    "area": r.pickup_area,
                    "lat": r.pickup_lat,
                    "lng": r.pickup_lng,
                },
                "destination": {
                    "id": f"hd-{r.id}",
                    "name": r.dest_name,
                    "area": r.dest_area,
                    "lat": r.dest_lat,
                    "lng": r.dest_lng,
                },
                "distance_km": r.distance_km,
                "duration_min": r.duration_min,
                "lowest_fare_inr": r.lowest_fare_inr,
                "cheapest_provider": r.cheapest_provider,
                "searched_at": r.searched_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.post("/history", status_code=status.HTTP_201_CREATED)
def add_history_entry(
    payload: SearchHistoryCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    consent = db.execute(
        select(UserConsent).where(
            UserConsent.user_id == user.id, UserConsent.consent_type == "history_retention"
        )
    ).scalar_one_or_none()
    if consent and not consent.granted:
        return {"stored": False, "reason": "history_retention consent not granted"}

    row = SearchHistory(
        user_id=user.id,
        pickup_name=payload.pickup.name,
        pickup_area=payload.pickup.area,
        pickup_lat=payload.pickup.lat,
        pickup_lng=payload.pickup.lng,
        dest_name=payload.destination.name,
        dest_area=payload.destination.area,
        dest_lat=payload.destination.lat,
        dest_lng=payload.destination.lng,
        distance_km=payload.distance_km,
        duration_min=payload.duration_min,
        lowest_fare_inr=payload.lowest_fare_inr,
        cheapest_provider=payload.cheapest_provider,
    )
    db.add(row)
    db.commit()
    return {"stored": True, "id": row.id}


@router.delete("/history", status_code=status.HTTP_204_NO_CONTENT)
def clear_user_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    db.execute(delete(SearchHistory).where(SearchHistory.user_id == user.id))
    db.commit()
