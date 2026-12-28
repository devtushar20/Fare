# FARE — Setup & Deployment Guide

## 1. Local Development Setup

### Prerequisites
- Python 3.10+
- Node.js 20+ and npm
- Optional for production parity: Docker (PostgreSQL + PostGIS 16, Redis 7)

### Step A — Environment Variables
1. Copy `.env.example` to `.env` in the repository root:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Update `JWT_SECRET_KEY` and any official partner API credentials you hold.
3. For zero-config local testing, `DATABASE_URL=sqlite:///./fare_dev.db` and in-memory TTL caching work out of the box.

### Step B — Run Backend (FastAPI)
```powershell
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
Open Swagger API docs at `http://127.0.0.1:8000/docs`.

### Step C — Run Web App (React + Vite + TypeScript)
```powershell
cd web
npm install
npm run dev
```
Open `http://localhost:5173`. Vite proxies `/api` requests automatically to `http://127.0.0.1:8000`.

### Step D — Run Mobile App (React Native + Expo)
```powershell
cd mobile
npm install
npx expo start
```
Set `EXPO_PUBLIC_API_BASE_URL` to your machine's LAN IP (e.g. `http://192.168.1.10:8000/api/v1`) when testing on physical Android/iOS devices (`10.0.2.2` is pre-configured for Android Emulator).

---

## 2. Production Deployment (Docker Compose / Cloud)

### Full Stack Containerized Launch (Postgres + PostGIS + Redis + FastAPI + Nginx Web)
```bash
docker compose up --build -d
```
`docker-compose.yml` provisions:
- `postgis/postgis:16-3.4` initialized with `backend/db/schema.sql` (`GEOGRAPHY(POINT, 4326)` + GiST spatial indexes)
- `redis:7-alpine`
- `backend` (`uvicorn app.main:app` on port `8000`)
- `web` (production Vite build served via Nginx on port `5173`)

### Android & iOS Store Builds (EAS Build)
1. Install EAS CLI (`npm install -g eas-cli`) and configure `mobile/app.config.ts`.
2. Build Android AAB / APK:
   ```bash
   cd mobile && eas build --platform android --profile production
   ```
3. Build iOS IPA (requires Apple Developer account for Apple Sign-In & APNs):
   ```bash
   cd mobile && eas build --platform ios --profile production
   ```
4. Host Apple `apple-app-site-association` and Android `assetlinks.json` at `https://faremobility.in/.well-known/` for Universal Links & App Links.
