# FARE — Multi-Platform Ride Comparison

FARE compares real-time and benchmark ride fares across Uber, Ola, Rapido, inDrive, and ONDC Mobility, with road routing via OSRM and deep-link handoff to provider apps.

## Repository Structure

- `backend/` — FastAPI backend, SQLAlchemy 2.0 models, PostgreSQL/PostGIS schema (`backend/db/schema.sql`), and pytest suite
- `web/` — React + TypeScript + Vite web application
- `mobile/` — React Native + Expo mobile app
- `docs/` — Architecture, API spec, and security documentation

## Local Development

1. Copy `.env.example` to `.env` in the repository root and customize values for local use.
2. **Backend**:
   ```bash
   cd backend
   pip install -r requirements.txt
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```
   Local development defaults to SQLite (`sqlite:///./fare_dev.db`).
3. **Web**:
   ```bash
   cd web
   npm install
   npm run build   # production typecheck + Vite bundle
   npm run dev     # local dev server on http://localhost:5173
   ```
4. **Docker Compose** (PostgreSQL + PostGIS, Redis, Backend, Web):
   `docker-compose.yml` uses `APP_ENV=development` for local convenience.

## Production & Vercel Requirements

When `APP_ENV=production` or `VERCEL` is set, the backend refuses to start unless:
- `DATABASE_URL` points to PostgreSQL (`sqlite` is rejected in production/Vercel)
- `JWT_SECRET_KEY`, `AFFILIATE_WEBHOOK_SECRET`, and `ADMIN_API_KEY` are set to non-placeholder values

### Security & Feature Flags

- `ADMIN_API_KEY` — Required via `X-Admin-Key` header on `/api/v1/monetization/referrals/summary` and `/api/v1/analytics/kpis` (never expose in frontend code).
- `ENABLE_DEMO_PREMIUM` (default `false`) — Gates `/api/v1/monetization/premium/activate`.
- `ENABLE_OUTAGE_SIMULATION` (default `false`) — Gates `simulate_outage_providers` in `/api/v1/compare`.
- `TRUST_PROXY` (default `false`) — Trusts `x-forwarded-for` for rate limiting (always trusted on Vercel).
- `ONDC_ENABLED` (default `false`) and `ONDC_REGISTRY_URL` — Gates `/api/v1/providers/ondc/on_search` and enables Beckn Ed25519 + BLAKE-512 signature verification against the ONDC registry.

## Testing

Offline unit and security tests (mocked OSRM/Nominatim, skipped `integration` tests):
```bash
cd backend
pytest -v
```

Live network integration tests (requires internet access to OSRM):
```bash
cd backend
pytest -m integration -v
```
