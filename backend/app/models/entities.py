"""SQLAlchemy 2.0 ORM models compatible with PostgreSQL and SQLite."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator


class PGUuidOrString(TypeDecorator):
    """Store native UUID on PostgreSQL (matching schema.sql) and String(36) on SQLite."""

    impl = String(36)
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=False))
        return dialect.type_descriptor(String(36))


_JSON_VARIANT = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid_str() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(PGUuidOrString(), primary_key=True, default=_uuid_str)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone_e164: Mapped[str | None] = mapped_column(String(20), nullable=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    auth_provider: Mapped[str] = mapped_column(String(32), default="email", nullable=False)
    provider_subject: Mapped[str | None] = mapped_column(String(255), nullable=True)
    preferred_currency: Mapped[str] = mapped_column(String(8), default="INR", nullable=False)
    preferred_category: Mapped[str] = mapped_column(String(32), default="all", nullable=False)
    tier: Mapped[str] = mapped_column(String(24), default="free", nullable=False)  # free | premium
    premium_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notifications_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    consents: Mapped[list["UserConsent"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    saved_places: Mapped[list["SavedPlace"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    favourite_routes: Mapped[list["FavouriteRoute"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    history: Mapped[list["SearchHistory"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    fare_alerts: Mapped[list["FareAlert"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    push_devices: Mapped[list["PushDevice"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class UserConsent(Base):
    __tablename__ = "user_consents"
    __table_args__ = (UniqueConstraint("user_id", "consent_type", name="uq_user_consent_type"),)

    id: Mapped[str] = mapped_column(PGUuidOrString(), primary_key=True, default=_uuid_str)
    user_id: Mapped[str] = mapped_column(PGUuidOrString(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    consent_type: Mapped[str] = mapped_column(String(64), nullable=False)
    granted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    notice_version: Mapped[str] = mapped_column(String(24), default="v1.0-dpdp-2023", nullable=False)
    ip_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    user: Mapped[User] = relationship(back_populates="consents")


class SavedPlace(Base):
    __tablename__ = "saved_places"

    id: Mapped[str] = mapped_column(PGUuidOrString(), primary_key=True, default=_uuid_str)
    user_id: Mapped[str] = mapped_column(PGUuidOrString(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    place_kind: Mapped[str] = mapped_column(String(24), default="custom", nullable=False)  # home | work | airport | custom
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    area: Mapped[str] = mapped_column(String(255), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    user: Mapped[User] = relationship(back_populates="saved_places")


class FavouriteRoute(Base):
    __tablename__ = "favourite_routes"

    id: Mapped[str] = mapped_column(PGUuidOrString(), primary_key=True, default=_uuid_str)
    user_id: Mapped[str] = mapped_column(PGUuidOrString(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    pickup_name: Mapped[str] = mapped_column(String(255), nullable=False)
    pickup_area: Mapped[str] = mapped_column(String(255), nullable=False)
    pickup_lat: Mapped[float] = mapped_column(Float, nullable=False)
    pickup_lng: Mapped[float] = mapped_column(Float, nullable=False)
    dest_name: Mapped[str] = mapped_column(String(255), nullable=False)
    dest_area: Mapped[str] = mapped_column(String(255), nullable=False)
    dest_lat: Mapped[float] = mapped_column(Float, nullable=False)
    dest_lng: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    user: Mapped[User] = relationship(back_populates="favourite_routes")


class SearchHistory(Base):
    __tablename__ = "search_history"
    __table_args__ = (Index("idx_search_history_user_searched", "user_id", "searched_at"),)

    id: Mapped[str] = mapped_column(PGUuidOrString(), primary_key=True, default=_uuid_str)
    user_id: Mapped[str] = mapped_column(PGUuidOrString(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    pickup_name: Mapped[str] = mapped_column(String(255), nullable=False)
    pickup_area: Mapped[str] = mapped_column(String(255), nullable=False)
    pickup_lat: Mapped[float] = mapped_column(Float, nullable=False)
    pickup_lng: Mapped[float] = mapped_column(Float, nullable=False)
    dest_name: Mapped[str] = mapped_column(String(255), nullable=False)
    dest_area: Mapped[str] = mapped_column(String(255), nullable=False)
    dest_lat: Mapped[float] = mapped_column(Float, nullable=False)
    dest_lng: Mapped[float] = mapped_column(Float, nullable=False)
    distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    duration_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    lowest_fare_inr: Mapped[float | None] = mapped_column(Float, nullable=True)
    cheapest_provider: Mapped[str | None] = mapped_column(String(32), nullable=True)
    searched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    user: Mapped[User] = relationship(back_populates="history")


class ComparisonSnapshot(Base):
    __tablename__ = "comparison_snapshots"

    id: Mapped[str] = mapped_column(PGUuidOrString(), primary_key=True, default=_uuid_str)
    share_code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    user_id: Mapped[str | None] = mapped_column(PGUuidOrString(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    pickup_name: Mapped[str] = mapped_column(String(255), nullable=False)
    pickup_lat: Mapped[float] = mapped_column(Float, nullable=False)
    pickup_lng: Mapped[float] = mapped_column(Float, nullable=False)
    dest_name: Mapped[str] = mapped_column(String(255), nullable=False)
    dest_lat: Mapped[float] = mapped_column(Float, nullable=False)
    dest_lng: Mapped[float] = mapped_column(Float, nullable=False)
    distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    duration_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    route_source: Mapped[str] = mapped_column(String(32), nullable=False)
    lowest_fare_inr: Mapped[float | None] = mapped_column(Float, nullable=True)
    payload_json: Mapped[dict] = mapped_column(_JSON_VARIANT, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)


class TariffModel(Base):
    """Configurable regional tariff estimate parameters (not live quotes)."""

    __tablename__ = "tariff_models"
    __table_args__ = (UniqueConstraint("city", "provider_id", "category", name="uq_tariff_city_prov_cat"),)

    id: Mapped[str] = mapped_column(PGUuidOrString(), primary_key=True, default=_uuid_str)
    city: Mapped[str] = mapped_column(String(64), default="mumbai", nullable=False)
    provider_id: Mapped[str] = mapped_column(String(32), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    display_name: Mapped[str] = mapped_column(String(64), nullable=False)
    base_fare_inr: Mapped[float] = mapped_column(Float, nullable=False)
    per_km_inr: Mapped[float] = mapped_column(Float, nullable=False)
    per_min_inr: Mapped[float] = mapped_column(Float, nullable=False)
    min_fare_inr: Mapped[float] = mapped_column(Float, nullable=False)
    typical_pickup_eta_min: Mapped[int] = mapped_column(Integer, nullable=False)
    avg_speed_kmh: Mapped[float] = mapped_column(Float, nullable=False)
    source_note: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class FareAlert(Base):
    __tablename__ = "fare_alerts"

    id: Mapped[str] = mapped_column(PGUuidOrString(), primary_key=True, default=_uuid_str)
    user_id: Mapped[str] = mapped_column(PGUuidOrString(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    route_label: Mapped[str] = mapped_column(String(120), nullable=False)
    pickup_name: Mapped[str] = mapped_column(String(255), nullable=False)
    pickup_lat: Mapped[float] = mapped_column(Float, nullable=False)
    pickup_lng: Mapped[float] = mapped_column(Float, nullable=False)
    dest_name: Mapped[str] = mapped_column(String(255), nullable=False)
    dest_lat: Mapped[float] = mapped_column(Float, nullable=False)
    dest_lng: Mapped[float] = mapped_column(Float, nullable=False)
    category: Mapped[str] = mapped_column(String(32), default="auto", nullable=False)
    target_max_fare_inr: Mapped[float] = mapped_column(Float, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_triggered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_observed_fare_inr: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    user: Mapped[User] = relationship(back_populates="fare_alerts")


class PushDevice(Base):
    __tablename__ = "push_devices"
    __table_args__ = (UniqueConstraint("platform", "device_token", name="uq_push_platform_token"),)

    id: Mapped[str] = mapped_column(PGUuidOrString(), primary_key=True, default=_uuid_str)
    user_id: Mapped[str] = mapped_column(PGUuidOrString(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    platform: Mapped[str] = mapped_column(String(16), nullable=False)  # android | ios | web
    device_token: Mapped[str] = mapped_column(String(512), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    user: Mapped[User] = relationship(back_populates="push_devices")


class ReferralClick(Base):
    __tablename__ = "referral_clicks"

    id: Mapped[str] = mapped_column(PGUuidOrString(), primary_key=True, default=_uuid_str)
    click_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    user_id: Mapped[str | None] = mapped_column(PGUuidOrString(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    provider_id: Mapped[str] = mapped_column(String(32), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    ride_name: Mapped[str] = mapped_column(String(64), nullable=False)
    quoted_fare: Mapped[float | None] = mapped_column(Float, nullable=True)
    quote_type: Mapped[str] = mapped_column(String(24), nullable=False)
    platform: Mapped[str] = mapped_column(String(16), default="web", nullable=False)
    converted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    commission_inr: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    converted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AdCampaign(Base):
    __tablename__ = "ad_campaigns"

    id: Mapped[str] = mapped_column(PGUuidOrString(), primary_key=True, default=_uuid_str)
    sponsor_name: Mapped[str] = mapped_column(String(80), nullable=False)
    headline: Mapped[str] = mapped_column(String(140), nullable=False)
    cta_label: Mapped[str] = mapped_column(String(40), nullable=False)
    target_url: Mapped[str] = mapped_column(String(512), nullable=False)
    city: Mapped[str] = mapped_column(String(64), default="mumbai", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    impressions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class AnalyticsEvent(Base):
    __tablename__ = "analytics_events"
    __table_args__ = (Index("idx_analytics_name_time", "event_name", "created_at"),)

    id: Mapped[str] = mapped_column(PGUuidOrString(), primary_key=True, default=_uuid_str)
    user_id: Mapped[str | None] = mapped_column(PGUuidOrString(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    session_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    event_name: Mapped[str] = mapped_column(String(64), nullable=False)
    platform: Mapped[str] = mapped_column(String(16), default="web", nullable=False)
    properties_json: Mapped[dict] = mapped_column(_JSON_VARIANT, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
