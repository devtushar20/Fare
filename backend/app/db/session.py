"""Database engine, session lifecycle, serverless-safe auto-init, and reference seed helpers."""

import logging
from threading import Lock
from typing import Generator

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.models.entities import AdCampaign, Base, TariffModel

logger = logging.getLogger("fare.db")

_settings = get_settings()
_db_url = _settings.effective_database_url
_connect_args = {"check_same_thread": False} if _db_url.startswith("sqlite") else {}

engine = create_engine(
    _db_url,
    connect_args=_connect_args,
    pool_pre_ping=True,
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

_init_lock = Lock()
_initialized_url: str | None = None

# Configurable Mumbai regional tariff reference parameters (used ONLY when
# include_estimates=true & ENABLE_TARIFF_ESTIMATES=true, and NEVER labelled live).
DEFAULT_MUMBAI_TARIFF_MODELS = [
    ("rapido", "bike", "Rapido Bike", 18.0, 7.2, 0.4, 22.0, 2, 28.0),
    ("uber", "bike", "Uber Moto", 22.0, 8.0, 0.5, 25.0, 3, 27.0),
    ("ola", "bike", "Ola Bike", 20.0, 7.6, 0.4, 24.0, 4, 26.0),
    ("ondc", "auto", "ONDC Auto (Open Network)", 23.0, 12.6, 0.5, 23.0, 4, 22.0),
    ("rapido", "auto", "Rapido Auto", 24.0, 12.8, 0.6, 26.0, 3, 22.0),
    ("ola", "auto", "Ola Auto", 27.0, 14.2, 0.7, 29.0, 4, 21.0),
    ("uber", "auto", "Uber Auto", 29.0, 14.8, 0.7, 31.0, 4, 21.0),
    ("rapido", "mini", "Rapido Cab", 44.0, 15.2, 0.9, 55.0, 5, 24.0),
    ("ola", "mini", "Ola Mini", 50.0, 16.8, 1.0, 60.0, 5, 24.0),
    ("uber", "mini", "Uber Go", 54.0, 17.5, 1.0, 65.0, 4, 25.0),
    ("ola", "hatchback", "Ola Hatchback", 52.0, 17.2, 1.0, 62.0, 5, 24.0),
    ("uber", "hatchback", "Uber Go Hatchback", 56.0, 17.9, 1.0, 68.0, 5, 25.0),
    ("ola", "sedan", "Ola Prime Sedan", 68.0, 20.2, 1.2, 80.0, 6, 25.0),
    ("uber", "sedan", "Uber Sedan", 74.0, 21.5, 1.2, 88.0, 5, 26.0),
    ("ola", "suv", "Ola SUV", 108.0, 24.5, 1.4, 120.0, 8, 24.0),
    ("uber", "suv", "Uber XL", 118.0, 26.2, 1.5, 130.0, 7, 24.0),
    ("uber", "premium", "Uber Premier", 128.0, 28.5, 1.7, 145.0, 6, 26.0),
    ("ola", "premium", "Ola Luxe", 136.0, 30.0, 1.8, 155.0, 9, 25.0),
]


def init_db() -> None:
    """Create schema tables if missing and seed configurable regional tariff models."""
    global _initialized_url
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        existing_tariffs = db.execute(select(TariffModel.id).limit(1)).first()
        if not existing_tariffs:
            for prov, cat, disp, base, km, mn, min_fare, eta, spd in DEFAULT_MUMBAI_TARIFF_MODELS:
                db.add(
                    TariffModel(
                        city="mumbai",
                        provider_id=prov,
                        category=cat,
                        display_name=disp,
                        base_fare_inr=base,
                        per_km_inr=km,
                        per_min_inr=mn,
                        min_fare_inr=min_fare,
                        typical_pickup_eta_min=eta,
                        avg_speed_kmh=spd,
                        source_note="Mumbai regional tariff estimate benchmark (not a live provider quote)",
                    )
                )
        existing_ads = db.execute(select(AdCampaign.id).limit(1)).first()
        if not existing_ads:
            db.add(
                AdCampaign(
                    sponsor_name="CSMIA Airport Express Lounge",
                    headline="Flying out of Mumbai T2? Pre-book fast-track lounge & baggage assist.",
                    cta_label="View Offer",
                    target_url="https://csmia.adani.com/",
                    city="mumbai",
                    is_active=True,
                )
            )
        db.commit()
    _initialized_url = str(engine.url)


def ensure_db_initialized() -> None:
    """Idempotently initialize schema & seeds even when ASGI skips lifespan startup."""
    current_url = str(engine.url)
    if _initialized_url == current_url:
        return
    with _init_lock:
        if _initialized_url != current_url:
            logger.info("Initializing database schema and seed data")
            init_db()


def get_db() -> Generator[Session, None, None]:
    ensure_db_initialized()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
