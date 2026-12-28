"""Provider registry and tariff benchmark estimator fallback (thread/async-safe)."""

from __future__ import annotations

from dataclasses import dataclass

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


@dataclass(frozen=True)
class TariffBenchmark:
    provider_id: str
    category: str
    display_name: str
    base_fare_inr: float
    per_km_inr: float
    per_min_inr: float
    min_fare_inr: float
    typical_pickup_eta_min: int
    avg_speed_kmh: float
    source_note: str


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


def load_active_tariff_benchmarks(db: Session, city: str = "mumbai") -> dict[str, list[TariffBenchmark]]:
    """Preload active regional tariff benchmark rows into immutable DTOs before async fan-out."""
    rows = db.execute(
        select(TariffModel).where(
            TariffModel.city == city,
            TariffModel.is_active.is_(True),
        )
    ).scalars().all()
    by_provider: dict[str, list[TariffBenchmark]] = {}
    for tm in rows:
        by_provider.setdefault(tm.provider_id, []).append(
            TariffBenchmark(
                provider_id=tm.provider_id,
                category=tm.category,
                display_name=tm.display_name,
                base_fare_inr=float(tm.base_fare_inr),
                per_km_inr=float(tm.per_km_inr),
                per_min_inr=float(tm.per_min_inr),
                min_fare_inr=float(tm.min_fare_inr),
                typical_pickup_eta_min=int(tm.typical_pickup_eta_min),
                avg_speed_kmh=max(1.0, float(tm.avg_speed_kmh or 20.0)),
                source_note=tm.source_note,
            )
        )
    return by_provider


def build_estimated_quotes_for_provider(
    tariffs_by_provider: dict[str, list[TariffBenchmark]],
    adapter: BaseRideProviderAdapter,
    req: ProviderQuoteRequest,
    ttl_seconds: int,
) -> list[NormalizedQuote]:
    """Compute clearly-labelled indicative estimates from DB tariff benchmarks (never marked live)."""
    if req.distance_km is None:
        return []

    models = tariffs_by_provider.get(adapter.provider_id, [])
    quotes: list[NormalizedQuote] = []
    for tm in models:
        dur_min = (
            req.duration_min
            if req.duration_min is not None and req.distance_km == 0
            else max(5, int(round((req.distance_km / tm.avg_speed_kmh) * 60.0 + 2)))
        )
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
