"""Provider registry and tariff benchmark estimator fallback."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import TariffModel
from app.providers.base import (
    BaseRideProviderAdapter,
    NormalizedQuote,
    ProviderQuoteRequest,
)
from app.providers.indrive import InDriveAdapter
from app.providers.ola import OlaAdapter
from app.providers.ondc_beckn import OndcBecknAdapter
from app.providers.rapido import RapidoAdapter
from app.providers.uber import UberAdapter


def get_provider_adapters() -> list[BaseRideProviderAdapter]:
    return [
        RapidoAdapter(),
        UberAdapter(),
        OlaAdapter(),
        OndcBecknAdapter(),
        InDriveAdapter(),
    ]


def get_adapter_map() -> dict[str, BaseRideProviderAdapter]:
    return {adapter.provider_id: adapter for adapter in get_provider_adapters()}


def build_estimated_quotes_for_provider(
    db: Session,
    adapter: BaseRideProviderAdapter,
    req: ProviderQuoteRequest,
    ttl_seconds: int,
) -> list[NormalizedQuote]:
    """Compute clearly-labelled indicative estimates from DB tariff_models (never marked live)."""
    models = db.execute(
        select(TariffModel).where(
            TariffModel.city == "mumbai",
            TariffModel.provider_id == adapter.provider_id,
            TariffModel.is_active.is_(True),
        )
    ).scalars().all()

    quotes: list[NormalizedQuote] = []
    for tm in models:
        dur_min = max(5, int(round((req.distance_km / tm.avg_speed_kmh) * 60.0 + 2)))
        raw_fare = tm.base_fare_inr + (req.distance_km * tm.per_km_inr) + (dur_min * tm.per_min_inr)
        est_fare = round(max(tm.min_fare_inr, raw_fare))
        low_band = round(est_fare * 0.94)
        high_band = round(est_fare * 1.08)
        quotes.append(
            adapter.make_quote(
                req=req,
                ride_category=tm.category,
                ride_name=tm.display_name,
                fare=float(est_fare),
                fare_min=float(low_band),
                fare_max=float(high_band),
                quote_type="estimated",
                estimated_pickup_min=tm.typical_pickup_eta_min,
                journey_duration_min=dur_min,
                data_source="mumbai_tariff_benchmark_db",
                disclaimer=f"Indicative estimate only ({tm.source_note}). Verify final fare in {adapter.provider_name}.",
                ttl_seconds=ttl_seconds,
            )
        )
    return quotes
