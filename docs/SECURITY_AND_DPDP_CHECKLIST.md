# FARE — Security & India DPDP Act 2023 Compliance Checklist

## 1. Application & API Security Controls
- [x] **No Secrets in Frontend:** All provider tokens, JWT signing secrets, Google/Apple client IDs, webhook secrets, and PostHog keys reside strictly in backend `.env` / `Settings`.
- [x] **XSS Prevention:** Replaced all raw HTML string interpolation / `innerHTML` from the legacy HTML prototype with declarative React JSX escaping and backend `sanitize_text()` stripping `<...>` tags and control characters from external Nominatim responses.
- [x] **Rate Limiting:** `slowapi` rate limits applied on location search (`60/min`), reverse geocoding (`40/min`), comparison (`45/min`), nearby pickups (`25/min`), registration (`10/min`), and login (`15/min`).
- [x] **Password Security:** `bcrypt` salted hashing (cost factor 12) in `backend/app/services/auth.py`.
- [x] **Token Verification:** HS256 JWT access/refresh tokens with explicit `type` claim verification; Google (`google.oauth2.id_token`) and Apple (`appleid.apple.com` JWKS) signature verification without bypass.
- [x] **Security Headers Middleware:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: geolocation=(self)`.
- [x] **Input Validation:** Strict Pydantic v2 coordinate bounds (`lat` in `[-90, 90]`, `lng` in `[-180, 180]`), enum literals, and string length limits.
- [x] **Webhook Protection:** `/api/v1/monetization/referrals/convert` validates `X-Webhook-Secret`.
- [ ] **Production Secret Rotation:** Generate strong 64-char `JWT_SECRET_KEY` and `AFFILIATE_WEBHOOK_SECRET` before public deploy; disable `DEBUG=false`.
- [ ] **HTTPS / TLS Termination:** Terminate TLS via reverse proxy (Nginx / Cloudflare / AWS ALB) in production (required for browser Geolocation API on non-localhost origins and iOS Associated Domains).

---

## 2. India Digital Personal Data Protection (DPDP) Act 2023 Controls
- [x] **Granular Purpose-Specific Consents (`user_consents`):** Separate toggles for `location_search`, `history_retention`, `analytics`, and `marketing` — no bundled catch-all consent.
- [x] **Right to Withdraw Consent (`PUT /api/v1/users/me/consents`):** Withdrawing `history_retention` immediately deletes stored `SearchHistory` records for that user.
- [x] **Right to Access / Export (`GET /api/v1/users/me/export`):** Exports profile, saved places, favourite routes, and search history as JSON.
- [x] **Right to Erasure (`DELETE /api/v1/users/me`):** Cascades user deletion across consents, saved places, favourite routes, search history, fare alerts, and push tokens.
- [x] **No Background Location Harvesting:** GPS is requested foreground-only (`whenInUse`) and only when explicitly triggered by the user.
- [ ] **Multilingual Notice Localization:** Translate the DPDP Privacy Notice into Marathi and Hindi (Eighth Schedule languages) prior to general public launch in Maharashtra.
- [ ] **DPO Contact & Grievance Portal:** Publish designated Data Protection Officer email (`privacy@faremobility.in`) and response SLA workflow (<= 90 days).
