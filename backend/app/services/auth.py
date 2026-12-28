"""Authentication, password hashing, JWT tokens, and Google/Apple Sign-In verification."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.session import get_db
from app.models.entities import User, UserConsent

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_token(user_id: str, email: str, token_type: str = "access") -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    if token_type == "refresh":
        exp = now + timedelta(days=settings.refresh_token_expire_days)
    else:
        exp = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {
        "sub": user_id,
        "email": email,
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str, expected_type: str = "access") -> dict[str, Any]:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token.",
        ) from exc
    if payload.get("type") != expected_type:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type.",
        )
    return payload


def verify_google_id_token(raw_id_token: str) -> dict[str, Any]:
    settings = get_settings()
    if not settings.google_client_id:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Google Sign-In is not configured on the server (GOOGLE_CLIENT_ID missing).",
        )
    try:
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token as google_id_token

        info = google_id_token.verify_oauth2_token(
            raw_id_token,
            google_requests.Request(),
            settings.google_client_id,
        )
        return {
            "sub": info["sub"],
            "email": info["email"],
            "name": info.get("name") or info["email"].split("@")[0],
        }
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google ID token.",
        ) from exc


def verify_apple_identity_token(identity_token: str) -> dict[str, Any]:
    settings = get_settings()
    audiences = [x for x in (settings.apple_bundle_id, settings.apple_services_id) if x]
    if not audiences:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Apple Sign-In client IDs are not configured on the server.",
        )
    try:
        jwks_client = jwt.PyJWKClient("https://appleid.apple.com/auth/keys")
        signing_key = jwks_client.get_signing_key_from_jwt(identity_token)
        claims = jwt.decode(
            identity_token,
            signing_key.key,
            algorithms=["RS256"],
            audience=audiences,
            issuer="https://appleid.apple.com",
        )
        sub = claims["sub"]
        email = claims.get("email") or f"{sub}@privaterelay.appleid.com"
        return {"sub": sub, "email": email, "name": email.split("@")[0]}
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Apple identity token.",
        ) from exc


def serialize_user(db: Session, user: User) -> dict[str, Any]:
    consent_rows = db.execute(
        select(UserConsent).where(UserConsent.user_id == user.id)
    ).scalars().all()
    consents = {row.consent_type: row.granted for row in consent_rows}
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "phone_e164": user.phone_e164,
        "auth_provider": user.auth_provider,
        "preferred_currency": user.preferred_currency,
        "preferred_category": user.preferred_category,
        "tier": user.tier,
        "notifications_enabled": user.notifications_enabled,
        "consents": consents,
    }


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not creds or not creds.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    payload = decode_token(creds.credentials, expected_type="access")
    user = db.execute(
        select(User).where(User.id == payload["sub"], User.is_active.is_(True))
    ).scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or deactivated.",
        )
    return user


def get_optional_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    if not creds or not creds.credentials:
        return None
    try:
        payload = decode_token(creds.credentials, expected_type="access")
    except HTTPException:
        return None
    return db.execute(
        select(User).where(User.id == payload["sub"], User.is_active.is_(True))
    ).scalar_one_or_none()
