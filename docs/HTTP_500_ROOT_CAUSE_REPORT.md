# FARE — HTTP 500 Internal Server Error Root Cause Report

**Date:** 2026-12-28  
**Scope:** Backend (`backend/app/`) across Local Development, Serverless (`vercel.json`), Database, Routing, and Provider Fan-out.

---

## 1. Root Causes Identified & Reproduced

### Root Cause 1 (Primary Serverless 500): Relative SQLite on Read-Only FS & Skipped ASGI `lifespan`
- **Where:** `backend/app/config.py`, `backend/app/db/session.py`, `backend/app/main.py`
- **What Happened:**
  1. `vercel.json` configures FARE's `backend` as a Vercel Python serverless FastAPI service. On Vercel (`/var/task`), the application filesystem is **read-only**. `Settings.database_url` defaulted to `"sqlite:///./fare_dev.db"`, causing `sqlite3.OperationalError: unable to open database file` / `attempt to write a readonly database` when no managed PostgreSQL `DATABASE_URL` was supplied.
  2. Even on writable filesystems, serverless ASGI adapters and direct `TestClient(app)` invocations can skip FastAPI's `lifespan` context manager. Because `init_db()` was called *only* inside `lifespan`, the first `POST /api/v1/compare` or `GET /api/v1/monetization/ads/slot` failed immediately with:
     - **Reproduced Output:** `No-lifespan fresh DB compare -> 500 Internal Server Error` (`sqlalchemy.exc.OperationalError: no such table: tariff_models`).
  3. Cloud `postgres://...` and `postgresql://...` connection strings were not normalized to `postgresql+psycopg://...`, which fails with `NoSuchModuleError` under SQLAlchemy 2.x + `psycopg`.

### Root Cause 2: Concurrent `asyncio.gather` Sharing One Synchronous SQLAlchemy `Session`
- **Where:** `backend/app/services/comparison.py`, `backend/app/services/nearby_pickup.py`, `backend/app/providers/registry.py`
- **What Happened:** `compare_nearby_pickups` ran 3 parallel `run_comparison` tasks via `asyncio.gather`, and each `run_comparison` ran 5 `_run_single_adapter` tasks via `asyncio.gather`, all querying `db: Session` after `await compute_route(...)`. Sharing a single synchronous SQLAlchemy `Session` across concurrent async tasks causes `InvalidRequestError` / `PendingRollbackError` under PostgreSQL (`psycopg`) or after any DB rollback.

### Root Cause 3: Unhandled DB Write & Malformed Payload Exceptions + Split Rate Limiters
- **Where:** `backend/app/api/v1/compare.py`, `monetization.py`, `analytics.py`, `providers.py`, `location.py`, `auth.py`, `main.py`
- **What Happened:**
  1. Non-critical telemetry/snapshot/impression writes (`ComparisonSnapshot`, `AnalyticsEvent`, `AdCampaign.impressions`) had no `try/except/rollback` isolation, meaning a transient DB write failure aborted the entire `POST /compare` or `GET /ads/slot`.
  2. `ComparisonSnapshot.distance_km` and `duration_min` (and `SearchHistory`) were `NOT NULL` in ORM/schemas, which would raise `IntegrityError` whenever road routing was unavailable (`distance_km=None`).
  3. `POST /api/v1/providers/ondc/on_search` called `await request.json()` without error handling, throwing HTTP 500 on malformed JSON instead of `400 Bad Request`.
  4. `main.py`, `location.py`, `compare.py`, and `auth.py` each instantiated separate `SlowAPI` `Limiter` objects, and `get_remote_address` lacked proxy (`X-Forwarded-For`) awareness.
  5. `main.py` lacked global `SQLAlchemyError` (`503`) and `Exception` (`500` with `error_id` + redacted traceback logging) handlers.

### Root Cause 4: Provider Division/Null Edge Cases
- **Where:** `backend/app/providers/registry.py`, `uber.py`, `ola.py`
- **What Happened:** `tm.avg_speed_kmh <= 0` in DB would cause `ZeroDivisionError`; `req.duration_min * 60` in `UberAdapter` and `float(... or req.duration_min)` in `OlaAdapter` would raise `TypeError` when `duration_min` is `None` during `routing_unavailable`.

---

## 2. Fixes Applied (Exact Files Modified)

| File | Fix Applied |
|---|---|
| `backend/app/config.py` | Added `resolve_database_url()` normalizing `postgres://` / `postgresql://` -> `postgresql+psycopg://` and relocating default SQLite to `/tmp/fare_dev.db` when `VERCEL` / `AWS_LAMBDA_FUNCTION_NAME` is set or CWD is read-only. |
| `backend/app/db/session.py` | Added lock-guarded idempotent `ensure_db_initialized()` called both in `lifespan` and `get_db()`. |
| `backend/app/models/entities.py` & `backend/db/schema.sql` & `backend/app/schemas/account.py` | Made `ComparisonSnapshot.distance_km`, `duration_min`, and `SearchHistory.distance_km`, `duration_min` nullable (`float \| None`, `int \| None`). |
| `backend/app/core/rate_limit.py` & `backend/app/core/logging_utils.py` | Created single shared proxy-aware `limiter` and `RedactingFilter` logger masking tokens, passwords, and raw coordinates. |
| `backend/app/providers/registry.py`, `services/comparison.py`, `services/nearby_pickup.py` | Preload `TariffBenchmark` immutable DTOs once before `asyncio.gather`, added `avg_speed_kmh >= 1.0` guard, null-safe `duration_min` in `uber.py`/`ola.py`/`base.py`. |
| `backend/app/api/v1/compare.py`, `monetization.py`, `analytics.py`, `providers.py`, `main.py` | Guarded optional snapshot/telemetry DB commits with rollback + logging; added `400` JSON validation in `/ondc/on_search`; added global `SQLAlchemyError` (`503`) and `Exception` (`500` with `error_id`) handlers. |

---

## 3. Verification Results (Observed After Final Edits)

| Test | Expected | Actual Result | Status |
|---|---|---|---|
| Serverless No-Lifespan Fresh DB (`POST /api/v1/compare`) | Auto-initializes schema & seeds, returns `200` | `200 OK` (`osrm_road`, `10.27 km`) | **PASS** |
| Database URL Normalization & Vercel `/tmp` Relocation | Rewrites `postgres://` and relocates default SQLite under `VERCEL=1` | Unit tests passed | **PASS** |
| Malformed JSON on `/api/v1/providers/ondc/on_search` | Returns `400 Bad Request`, not `500` | `400 Bad Request` | **PASS** |
| Live HTTP `GET /api/v1/health`, `POST /api/v1/compare`, `/locations/search`, `/locations/reverse`, `/locations/route` | All `200 OK` with zero 500s | All `200 OK` (`live_api_audit.py`: 11/11 PASS; `pytest`: 23/23 PASS) | **PASS** |

---

## 4. Remaining External Deployment Limitations
- On Vercel, `/tmp/fare_dev.db` is ephemeral per serverless instance; for persistent multi-instance user accounts and history in production, configure a managed PostgreSQL + PostGIS `DATABASE_URL` and Redis `REDIS_URL`.
