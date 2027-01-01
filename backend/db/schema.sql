-- =============================================================================
-- FARE — Canonical PostgreSQL + PostGIS Production Schema
-- Launch Market: Mumbai, India (SRID 4326 WGS84)
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 1. Users & Authentication
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email VARCHAR(255) UNIQUE NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    phone_e164 VARCHAR(20),
    password_hash VARCHAR(255),
    auth_provider VARCHAR(32) NOT NULL DEFAULT 'email', -- email | google | apple
    provider_subject VARCHAR(255),
    preferred_currency VARCHAR(8) NOT NULL DEFAULT 'INR',
    preferred_category VARCHAR(32) NOT NULL DEFAULT 'all',
    tier VARCHAR(24) NOT NULL DEFAULT 'free', -- free | premium
    premium_expires_at TIMESTAMPTZ,
    notifications_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_users_provider_sub ON users(auth_provider, provider_subject);

-- 2. DPDP Act 2023 Granular Consents
CREATE TABLE IF NOT EXISTS user_consents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    consent_type VARCHAR(64) NOT NULL, -- location_search | history_retention | analytics | marketing
    granted BOOLEAN NOT NULL,
    notice_version VARCHAR(24) NOT NULL DEFAULT 'v1.0-dpdp-2023',
    ip_hash VARCHAR(64),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, consent_type)
);

-- 3. Saved Places & Favourite Routes (with PostGIS Geography)
CREATE TABLE IF NOT EXISTS saved_places (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label VARCHAR(80) NOT NULL, -- Home | Work | Custom
    place_kind VARCHAR(24) NOT NULL DEFAULT 'custom', -- home | work | airport | custom
    name VARCHAR(255) NOT NULL,
    area VARCHAR(255) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    geom GEOGRAPHY(POINT, 4326) GENERATED ALWAYS AS (
        ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
    ) STORED,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_saved_places_geom ON saved_places USING GIST(geom);
CREATE INDEX IF NOT EXISTS idx_saved_places_user ON saved_places(user_id);

CREATE TABLE IF NOT EXISTS favourite_routes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label VARCHAR(120) NOT NULL,
    pickup_name VARCHAR(255) NOT NULL,
    pickup_area VARCHAR(255) NOT NULL,
    pickup_lat DOUBLE PRECISION NOT NULL,
    pickup_lng DOUBLE PRECISION NOT NULL,
    pickup_geom GEOGRAPHY(POINT, 4326) GENERATED ALWAYS AS (
        ST_SetSRID(ST_MakePoint(pickup_lng, pickup_lat), 4326)::geography
    ) STORED,
    dest_name VARCHAR(255) NOT NULL,
    dest_area VARCHAR(255) NOT NULL,
    dest_lat DOUBLE PRECISION NOT NULL,
    dest_lng DOUBLE PRECISION NOT NULL,
    dest_geom GEOGRAPHY(POINT, 4326) GENERATED ALWAYS AS (
        ST_SetSRID(ST_MakePoint(dest_lng, dest_lat), 4326)::geography
    ) STORED,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_fav_routes_user ON favourite_routes(user_id);

-- 4. Search & Comparison History
CREATE TABLE IF NOT EXISTS search_history (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    pickup_name VARCHAR(255) NOT NULL,
    pickup_area VARCHAR(255) NOT NULL,
    pickup_lat DOUBLE PRECISION NOT NULL,
    pickup_lng DOUBLE PRECISION NOT NULL,
    dest_name VARCHAR(255) NOT NULL,
    dest_area VARCHAR(255) NOT NULL,
    dest_lat DOUBLE PRECISION NOT NULL,
    dest_lng DOUBLE PRECISION NOT NULL,
    distance_km DOUBLE PRECISION,
    duration_min INTEGER,
    lowest_fare_inr DOUBLE PRECISION,
    cheapest_provider VARCHAR(32),
    searched_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_search_history_user_time ON search_history(user_id, searched_at DESC);

-- 5. Comparison Snapshots (for Share Comparison & Price History/Trends)
CREATE TABLE IF NOT EXISTS comparison_snapshots (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    share_code VARCHAR(16) UNIQUE NOT NULL,
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    pickup_name VARCHAR(255) NOT NULL,
    pickup_lat DOUBLE PRECISION NOT NULL,
    pickup_lng DOUBLE PRECISION NOT NULL,
    dest_name VARCHAR(255) NOT NULL,
    dest_lat DOUBLE PRECISION NOT NULL,
    dest_lng DOUBLE PRECISION NOT NULL,
    distance_km DOUBLE PRECISION,
    duration_min INTEGER,
    route_source VARCHAR(32) NOT NULL,
    lowest_fare_inr DOUBLE PRECISION,
    payload_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE comparison_snapshots ADD COLUMN IF NOT EXISTS lowest_fare_inr DOUBLE PRECISION;

CREATE INDEX IF NOT EXISTS idx_snapshots_route_time ON comparison_snapshots(pickup_name, dest_name, created_at DESC);

-- 6. Configurable Regional Tariff Benchmark Models (Not Hardcoded Production Fares)
CREATE TABLE IF NOT EXISTS tariff_models (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    city VARCHAR(64) NOT NULL DEFAULT 'mumbai',
    provider_id VARCHAR(32) NOT NULL,
    category VARCHAR(32) NOT NULL,
    display_name VARCHAR(64) NOT NULL,
    base_fare_inr DOUBLE PRECISION NOT NULL,
    per_km_inr DOUBLE PRECISION NOT NULL,
    per_min_inr DOUBLE PRECISION NOT NULL,
    min_fare_inr DOUBLE PRECISION NOT NULL,
    typical_pickup_eta_min INTEGER NOT NULL,
    avg_speed_kmh DOUBLE PRECISION NOT NULL,
    source_note VARCHAR(255) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (city, provider_id, category)
);

-- 7. Fare Alerts & Push Notification Devices
CREATE TABLE IF NOT EXISTS fare_alerts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    route_label VARCHAR(120) NOT NULL,
    pickup_name VARCHAR(255) NOT NULL,
    pickup_lat DOUBLE PRECISION NOT NULL,
    pickup_lng DOUBLE PRECISION NOT NULL,
    dest_name VARCHAR(255) NOT NULL,
    dest_lat DOUBLE PRECISION NOT NULL,
    dest_lng DOUBLE PRECISION NOT NULL,
    category VARCHAR(32) NOT NULL DEFAULT 'auto',
    target_max_fare_inr DOUBLE PRECISION NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    last_triggered_at TIMESTAMPTZ,
    last_observed_fare_inr DOUBLE PRECISION,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS push_devices (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    platform VARCHAR(16) NOT NULL, -- android | ios | web
    device_token VARCHAR(512) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (platform, device_token)
);

-- 8. Monetization: Referral Click Attribution, Sponsored Ads, Premium Subscriptions
CREATE TABLE IF NOT EXISTS referral_clicks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    click_code VARCHAR(32) UNIQUE NOT NULL,
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    provider_id VARCHAR(32) NOT NULL,
    category VARCHAR(32) NOT NULL,
    ride_name VARCHAR(64) NOT NULL,
    quoted_fare DOUBLE PRECISION,
    quote_type VARCHAR(24) NOT NULL,
    platform VARCHAR(16) NOT NULL DEFAULT 'web',
    converted BOOLEAN NOT NULL DEFAULT FALSE,
    commission_inr DOUBLE PRECISION NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    converted_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS ad_campaigns (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    sponsor_name VARCHAR(80) NOT NULL,
    headline VARCHAR(140) NOT NULL,
    cta_label VARCHAR(40) NOT NULL,
    target_url VARCHAR(512) NOT NULL,
    city VARCHAR(64) NOT NULL DEFAULT 'mumbai',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    impressions INTEGER NOT NULL DEFAULT 0,
    clicks INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 9. Privacy-Conscious Funnel Analytics
CREATE TABLE IF NOT EXISTS analytics_events (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    session_id VARCHAR(64),
    event_name VARCHAR(64) NOT NULL,
    platform VARCHAR(16) NOT NULL DEFAULT 'web',
    properties_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_analytics_event_time ON analytics_events(event_name, created_at DESC);
