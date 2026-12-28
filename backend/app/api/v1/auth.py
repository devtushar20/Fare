"""Authentication routes: registration, login, refresh, Google & Apple Sign-In."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import User, UserConsent
from app.schemas.account import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    SocialAuthRequest,
)
from app.services.auth import (
    create_token,
    decode_token,
    hash_password,
    serialize_user,
    verify_apple_identity_token,
    verify_google_id_token,
    verify_password,
)

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/auth", tags=["Authentication"])


def _upsert_consents(db: Session, user_id: str, consents: dict[str, bool]) -> None:
    allowed_keys = {"location_search", "history_retention", "analytics", "marketing"}
    for key, granted in consents.items():
        if key not in allowed_keys:
            continue
        existing = db.execute(
            select(UserConsent).where(UserConsent.user_id == user_id, UserConsent.consent_type == key)
        ).scalar_one_or_none()
        if existing:
            existing.granted = bool(granted)
        else:
            db.add(UserConsent(user_id=user_id, consent_type=key, granted=bool(granted)))


@router.post("/register", status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
def register(request: Request, payload: RegisterRequest, db: Session = Depends(get_db)) -> dict:
    email_norm = payload.email.strip().lower()
    existing = db.execute(select(User).where(User.email == email_norm)).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered.")

    user = User(
        email=email_norm,
        full_name=payload.full_name.strip(),
        phone_e164=payload.phone_e164,
        password_hash=hash_password(payload.password),
        auth_provider="email",
    )
    db.add(user)
    db.flush()
    _upsert_consents(db, user.id, payload.consents)
    db.commit()
    db.refresh(user)

    return {
        "access_token": create_token(user.id, user.email, "access"),
        "refresh_token": create_token(user.id, user.email, "refresh"),
        "token_type": "bearer",
        "user": serialize_user(db, user),
    }


@router.post("/login")
@limiter.limit("15/minute")
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_db)) -> dict:
    email_norm = payload.email.strip().lower()
    user = db.execute(
        select(User).where(User.email == email_norm, User.is_active.is_(True))
    ).scalar_one_or_none()
    if not user or not user.password_hash or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    return {
        "access_token": create_token(user.id, user.email, "access"),
        "refresh_token": create_token(user.id, user.email, "refresh"),
        "token_type": "bearer",
        "user": serialize_user(db, user),
    }


@router.post("/refresh")
def refresh_session(payload: RefreshRequest, db: Session = Depends(get_db)) -> dict:
    claims = decode_token(payload.refresh_token, expected_type="refresh")
    user = db.execute(
        select(User).where(User.id == claims["sub"], User.is_active.is_(True))
    ).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session invalidated.")
    return {
        "access_token": create_token(user.id, user.email, "access"),
        "refresh_token": create_token(user.id, user.email, "refresh"),
        "token_type": "bearer",
    }


def _social_login_upsert(
    db: Session,
    provider: str,
    subject: str,
    email: str,
    full_name: str,
) -> dict:
    email_norm = email.strip().lower()
    user = db.execute(
        select(User).where(User.auth_provider == provider, User.provider_subject == subject)
    ).scalar_one_or_none()
    if not user:
        user = db.execute(select(User).where(User.email == email_norm)).scalar_one_or_none()
    if not user:
        user = User(
            email=email_norm,
            full_name=full_name[:120],
            auth_provider=provider,
            provider_subject=subject,
        )
        db.add(user)
        db.flush()
        _upsert_consents(db, user.id, {"location_search": True, "history_retention": True, "analytics": False})
        db.commit()
        db.refresh(user)
    return {
        "access_token": create_token(user.id, user.email, "access"),
        "refresh_token": create_token(user.id, user.email, "refresh"),
        "token_type": "bearer",
        "user": serialize_user(db, user),
    }


@router.post("/google")
def google_sign_in(payload: SocialAuthRequest, db: Session = Depends(get_db)) -> dict:
    info = verify_google_id_token(payload.id_token)
    return _social_login_upsert(
        db=db,
        provider="google",
        subject=info["sub"],
        email=info["email"],
        full_name=payload.full_name or info["name"],
    )


@router.post("/apple")
def apple_sign_in(payload: SocialAuthRequest, db: Session = Depends(get_db)) -> dict:
    info = verify_apple_identity_token(payload.id_token)
    return _social_login_upsert(
        db=db,
        provider="apple",
        subject=info["sub"],
        email=info["email"],
        full_name=payload.full_name or info["name"],
    )
