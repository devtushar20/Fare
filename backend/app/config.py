"""Server-side application configuration loaded from environment variables."""

import os
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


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
    ondc_subscriber_id: str = ""
    ondc_unique_key_id: str = ""
    ondc_signing_private_key: str = ""

    # Push, Analytics & Affiliate
    fcm_server_key: str = ""
    apns_key_id: str = ""
    posthog_api_key: str = ""
    posthog_host: str = "https://app.posthog.com"
    affiliate_webhook_secret: str = "fare-affiliate-webhook-dev"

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
