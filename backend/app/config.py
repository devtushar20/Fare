"""Server-side application configuration loaded from environment variables."""

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _is_writable_dir(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".fare_write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True
    except Exception:
        return False


def resolve_database_url(raw_url: str) -> str:
    """Normalize Postgres URLs and relocate default SQLite away from read-only serverless dirs."""
    url = (raw_url or "").strip()
    if not url:
        url = "sqlite:///./fare_dev.db"

    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://") :]

    is_serverless = bool(os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"))
    if url == "sqlite:///./fare_dev.db" and (is_serverless or not _is_writable_dir(Path("."))):
        return "sqlite:////tmp/fare_dev.db"

    return url


class Settings(BaseSettings):
    """Centralized settings; secrets live exclusively on the backend."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "FARE"
    app_env: str = "development"
    debug: bool = True
    api_prefix: str = "/api/v1"
    public_base_url: str = "http://localhost:8000"
    frontend_origin: str = "http://localhost:5173"
    allowed_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://localhost:8081"
    )

    # Security & JWT
    jwt_secret_key: str = "fare-dev-secret-change-in-production-min-32-chars"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 30
    admin_api_key: str = ""
    trust_proxy: bool = False
    enable_demo_premium: bool = False
    enable_outage_simulation: bool = False

    # Social Auth
    google_client_id: str = ""
    apple_bundle_id: str = "com.faremobility.app"
    apple_services_id: str = "com.faremobility.web"

    # Database & Redis
    database_url: str = "sqlite:///./fare_dev.db"
    redis_url: str = ""

    # Location & Routing
    nominatim_base_url: str = "https://nominatim.openstreetmap.org"
    nominatim_user_agent: str = "FARE-Mobility-App/1.0 (contact@faremobility.in)"
    osrm_base_url: str = "https://router.project-osrm.org"
    osrm_timeout_seconds: float = 5.0
    google_maps_api_key: str = ""
    mapbox_access_token: str = ""

    # Comparison Engine
    provider_timeout_seconds: float = 4.5
    quote_ttl_seconds: int = 120
    enable_tariff_estimates: bool = True

    # Official Provider Partner Credentials
    uber_client_id: str = ""
    uber_server_token: str = ""
    uber_partner_approved: bool = False

    ola_base_url: str = "https://devapi.olacabs.com"
    ola_app_token: str = ""
    ola_corporate_token: str = ""
    ola_utm_source: str = "fare_india"

    rapido_partner_base_url: str = ""
    rapido_partner_api_key: str = ""

    indrive_partner_base_url: str = ""
    indrive_partner_api_key: str = ""

    # ONDC / Beckn Mobility BAP
    ondc_enabled: bool = False
    ondc_gateway_url: str = "https://staging.gateway.proteantech.in"
    ondc_registry_url: str = "https://staging.registry.ondc.org/lookup"
    ondc_subscriber_id: str = ""
    ondc_unique_key_id: str = ""
    ondc_signing_private_key: str = ""

    # Push, Analytics & Affiliate
    fcm_server_key: str = ""
    apns_key_id: str = ""
    posthog_api_key: str = ""
    posthog_host: str = "https://app.posthog.com"
    affiliate_webhook_secret: str = "fare-affiliate-webhook-dev"

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        """Refuse to start in production or on Vercel with SQLite or missing/placeholder secrets."""
        is_prod = self.app_env.strip().lower() == "production" or bool(os.getenv("VERCEL"))
        if not is_prod:
            return self

        if self.effective_database_url.startswith("sqlite"):
            raise ValueError(
                "Refusing to start in production/Vercel with SQLite database; configure PostgreSQL DATABASE_URL."
            )

        placeholders = {
            "",
            "fare-dev-secret-change-in-production-min-32-chars",
            "change-me-in-production-use-64-char-random-secret",
            "fare-affiliate-webhook-dev",
            "change-me-webhook-secret",
            "change-me-admin-api-key",
        }
        required = {
            "JWT_SECRET_KEY": self.jwt_secret_key,
            "AFFILIATE_WEBHOOK_SECRET": self.affiliate_webhook_secret,
            "ADMIN_API_KEY": self.admin_api_key,
        }
        invalid = [
            name
            for name, val in required.items()
            if not val or not val.strip() or val.strip() in placeholders or val.strip().startswith("change-me")
        ]
        if invalid:
            raise ValueError(
                f"Refusing to start in production/Vercel with missing or placeholder secrets: {', '.join(invalid)}"
            )
        return self

    @property
    def effective_database_url(self) -> str:
        return resolve_database_url(self.database_url)

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [item.strip() for item in self.allowed_origins.split(",") if item.strip()]
        for env_name in ("VERCEL_PROJECT_PRODUCTION_URL", "VERCEL_URL"):
            hostname = os.getenv(env_name)
            if hostname:
                origin = hostname if hostname.startswith("http") else f"https://{hostname}"
                if origin not in origins:
                    origins.append(origin)
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()
