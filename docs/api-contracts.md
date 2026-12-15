# ApplyMate API Contracts (`/api/v1`)

## Authentication
- `POST /api/v1/auth/register` — Register user (`email`, `password`, `timezone`), returns JWT + user profile.
- `POST /api/v1/auth/login` — Authenticate user, returns JWT + user profile.
- `GET /api/v1/auth/me` — Return current authenticated user profile.

## Applications
- `POST /api/v1/applications` — Create application (supports `Idempotency-Key` header; checks duplicates unless `allow_duplicate=true`).
- `GET /api/v1/applications` — Search/filter by `status`, `company_name`, `role_title`, `from_date`, `to_date`, `limit`, `offset`.
- `GET /api/v1/applications/{application_id}` — Fetch single owned application.
- `PATCH /api/v1/applications/{application_id}` — Update fields/status (supports `Idempotency-Key`; writes `application_events` entry).
- `GET /api/v1/applications/{application_id}/events` — Fetch audit event history.

## Follow-ups
- `POST /api/v1/follow-ups` — Create follow-up task linked to owned application (supports `Idempotency-Key`).
- `GET /api/v1/follow-ups` — List follow-ups (`status`, `due_before`, `limit`, `offset`).
- `GET /api/v1/follow-ups/{follow_up_id}` — Fetch single owned follow-up.
- `PATCH /api/v1/follow-ups/{follow_up_id}` — Update or mark complete (`completed_at` set in UTC).

## Dashboard & Voice
- `GET /api/v1/dashboard/summary` — SQL-computed application status counts and upcoming/overdue/completed follow-ups.
- `POST /api/v1/voice/session` — Mint short-lived OpenAI Realtime client secret + return server date/timezone context.
- `GET /api/v1/health` — API and PostgreSQL health check.
