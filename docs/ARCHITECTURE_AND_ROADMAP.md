# FARE — System Architecture & Implementation Roadmap

**Tagline:** *"Enter Once. Compare Everything. Choose Smarter."*  
**Launch Market:** Mumbai, India

---

## 1. Multi-Platform Monorepo Architecture

```text
Fare/
├── FARE — Multi-Platform Ride Comparison.html   # Original V1 prototype (preserved)
├── backend/                                     # Shared FastAPI REST API (Web + Android + iOS)
│   ├── app/
│   │   ├── main.py                              # FastAPI app, CORS, security headers, rate limiter
│   │   ├── config.py                            # Pydantic Settings (.env secrets, partner keys)
│   │   ├── db/                                  # SQLAlchemy 2.0 session + PostgreSQL/PostGIS & SQLite dev
│   │   ├── models/                              # ORM models (Users, SavedPlaces, Quotes, Alerts, Ads, Events)
│   │   ├── schemas/                             # Strict Pydantic v2 contracts
│   │   ├── providers/                           # Modular independent provider adapters
│   │   │   ├── base.py                          # Abstract adapter + normalized category/quote contracts
│   │   │   ├── uber.py                          # Uber Price Estimates API + Deep Link builder
│   │   │   ├── ola.py                           # Ola Corporate/Partner API + Deep Link builder
│   │   │   ├── rapido.py                        # Rapido Partner Adapter + Deep Link builder
│   │   │   ├── indrive.py                       # inDrive Adapter (explicit unavailable status + deep link)
│   │   │   └── ondc_beckn.py                    # ONDC Beckn Mobility BAP Adapter (Namma Yatri / ONDC)
│   │   ├── services/
│   │   │   ├── location.py                      # Curated Mumbai index + Nominatim/Google/Mapbox proxy + nearby
│   │   │   ├── routing.py                       # OSRM road distance/duration/polyline + fallback
│   │   │   ├── comparison.py                    # Parallel quote fan-out, normalization, smart ranking
│   │   │   ├── nearby_pickup.py                 # Fresh route + quote recalculation for nearby pickups
│   │   │   ├── auth.py                          # Password hashing, JWT, Google/Apple token verification
│   │   │   ├── cache.py                         # Redis + automatic in-memory TTL cache fallback
│   │   │   ├── alerts.py                        # Fare alert threshold evaluation & push triggers
│   │   │   └── monetization.py                  # Referral click attribution, sponsored slots, Premium tier
│   │   └── api/v1/                              # Versioned REST endpoints
│   ├── db/schema.sql                            # Canonical PostgreSQL + PostGIS DDL
│   └── tests/                                   # Pytest API, provider, comparison, nearby & security suite
├── web/                                         # React + TypeScript + Vite + Tailwind + Leaflet
├── mobile/                                      # React Native + Expo + TypeScript (Android & iOS)
├── docs/                                        # Audit, Architecture, API, Providers, Security, Deployment
├── docker-compose.yml                           # Postgres/PostGIS + Redis + FastAPI + Web
└── .env.example                                 # Complete environment variable template
```

---

## 2. High-Level Request & Data Flow

```text
[Web (React/Vite)]   [Android (Expo)]   [iOS (Expo)]
         \                  |                 /
          +-----------------+----------------+
                            | HTTPS / REST JSON
                            v
              [FastAPI API Gateway + SlowAPI]
               /       |          |         \
              v        v          v          v
       [Location]  [Routing]  [Comparison]  [Auth/DPDP/Ads]
       (Mumbai +   (OSRM +    (Async Fan-   (JWT, Consents,
       Nominatim/  Polyline)   out Engine)   Alerts, History)
       Google/Mapbox)             |
                        +---------+---------+---------+
                        |         |         |         |
                        v         v         v         v
                     [Uber]     [Ola]   [Rapido]  [inDrive / ONDC]
                        |
            [PostgreSQL + PostGIS]  <-->  [Redis Cache]
```

---

## 3. Core Architectural Principles

1. **Zero Fabricated Live Quotes:** Every quote carries `quote_type` (`"live"` | `"estimated"` | `"unavailable"`), `is_live` boolean, `quote_timestamp`, `expires_at`, and `data_source`. Providers lacking authorized live credentials report `integration_status: "partner_access_required"` (and optionally configurable regional benchmark estimates clearly marked `ESTIMATE` when `include_estimates=true`, never masquerading as live quotes).
2. **Fault-Isolated Parallel Provider Fan-Out:** Each adapter runs under an independent async timeout (`PROVIDER_TIMEOUT_SECONDS`, default `4.5s`). If one provider fails, times out, or lacks access, all other healthy providers and deep-link options still return in `provider_statuses` and `quotes`.
3. **Revenue Independence:** Referral attribution, clearly-labelled sponsored placements, and FARE Premium subscription entitlements never alter organic price sorting or recommendation math.
4. **DPDP Act 2023 Compliance by Design:** Granular opt-in consents (location search, history retention, analytics, marketing), one-click consent withdrawal, data export, and immediate account/history erasure.
5. **Single-Screen Search Discipline:** Web and mobile preserve one-page Pickup + Destination inputs with inline suggestion dropdowns directly beneath the active field, never bouncing users to disconnected search pages.

---

## 4. Phased Implementation Roadmap

| Phase | Scope | Key Deliverables |
|---|---|---|
| **Phase 1: Audit, Location & Map Upgrade** | Full audit, 60+ Mumbai location index, server geocoding/reverse-geocoding proxy, OSRM road routing, tap-on-map selection, distinct GPS blue dot, XSS elimination | `docs/AUDIT_REPORT.md`, `backend/app/services/location.py`, `routing.py`, React Leaflet Map |
| **Phase 2: Backend, DB & Comparison Engine** | FastAPI app, PostgreSQL/PostGIS + SQLite dev fallback, Redis/TTL cache, provider adapter interface, category/currency normalization, quote TTL & ranking | `backend/app/providers/*`, `services/comparison.py`, `db/schema.sql` |
| **Phase 3: Provider Integrations, Smart Pickup & Deep Links** | Uber/Ola/Rapido/inDrive/ONDC adapter modules, Smart Nearby Pickup fresh quote comparison, coordinate-preserving deep links + web/store fallbacks | `services/nearby_pickup.py`, `docs/PROVIDER_INTEGRATIONS.md`, Handoff modal |
| **Phase 4: Multi-Platform Mobile (Android & iOS)** | React Native + Expo TypeScript app sharing backend contracts, GPS permissions, `react-native-maps`, deep linking + app-not-installed fallback, push token registration, Apple/Google sign-in config | `mobile/` (`app.config.ts`, screens, components, tests) |
| **Phase 5: Accounts & Smart Features** | Auth (email + Google/Apple verification), saved Home/Work & favourite routes, Fare Alerts, Price History & Trends, Airport Mode, Share Comparison, DPDP controls | `api/v1/auth.py`, `users.py`, `smart.py` |
| **Phase 6: Monetization & Analytics** | Referral/affiliate click tracking & conversion webhooks, clearly-labelled non-intrusive Sponsored slot, FARE Premium gating, privacy-safe analytics KPIs | `api/v1/monetization.py`, `analytics.py` |
| **Phase 7: Testing, Security & Beta Readiness** | Pytest backend & integration suite, TypeScript & Vitest/Vite production build check, security & DPDP checklist, Mumbai beta readiness report | `backend/tests/*`, `docs/PRODUCTION_READINESS_REPORT.md` |
