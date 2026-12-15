# ApplyMate (`chaya-voice-agent`)

## Overview
ApplyMate is a real-time, multilingual (English, Hindi, Hinglish) voice-first AI job application management agent. Users speak naturally to log job applications, check statuses, update interview rounds, and create follow-up tasks backed by PostgreSQL.

## Problem Statement
Job seekers—especially freshers and active applicants—apply across LinkedIn, career pages, referrals, and recruiters, making manual spreadsheet trackers tedious to maintain. ApplyMate replaces manual form entry with an action-oriented voice coordinator that extracts structured data, clarifies missing fields, confirms mutations, and persists verified records.

## Key Features
- **Speech-to-Speech Voice Agent:** Real-time audio interaction supporting English, Hindi, and Hinglish with natural interruptions (powered by **Gemini Live API** via authenticated FastAPI WebSocket bridge, or OpenAI Realtime API via WebRTC when configured).
- **Verified Backend Tools:** Six focused function tools (`search_applications`, `get_application_summary`, `create_application`, `update_application_status`, `create_follow_up`, `list_follow_ups`) backed by FastAPI and PostgreSQL.
- **Confirmation & Honesty Guarantees:** Summarizes every write operation for user confirmation, uses `Idempotency-Key` headers to prevent duplicate writes, detects duplicate applications, and never claims success when a backend call fails.
- **Audit Trail & Live Dashboard:** Tracks every status change in `application_events` and syncs the Next.js dashboard, applications table, and follow-up list immediately after voice mutations.

## Architecture
See [docs/applymate-analysis-and-blueprint.md](docs/applymate-analysis-and-blueprint.md) for the full architectural blueprint, sequence diagrams, and ERD.

```text
User ↔ Next.js + WebRTC (@openai/agents/realtime) ↔ OpenAI Realtime API
                       ↓ (JWT + Idempotency-Key)
                 FastAPI Modular Monolith
                       ↓ (SQLAlchemy 2.x + Alembic)
                   PostgreSQL
```

## Technology Stack
- **Frontend:** Next.js 15, TypeScript, Tailwind CSS, `@openai/agents` (WebRTC), Zod
- **Backend:** Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic, PyJWT, Argon2 (`pwdlib`)
- **Database:** PostgreSQL
- **Testing & Containers:** Pytest, Docker, Docker Compose

## System Requirements
- Python 3.11+
- Node.js 20+ (tested on v22)
- PostgreSQL 13+ or Docker Desktop

## Installation & Environment Variables
1. Copy `.env.example` to `.env` at the repository root:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Update `.env` with your PostgreSQL `DATABASE_URL`, strong random strings for `APP_SECRET_KEY` and `JWT_SECRET_KEY`, and your `GEMINI_API_KEY` (or `OPENAI_API_KEY` if switching `VOICE_PROVIDER=openai`). **Never** prefix secrets with `NEXT_PUBLIC_`.

## Database Setup
Using Docker Compose (PostgreSQL):
```powershell
docker compose up -d postgres
```
Run Alembic migrations from `apps/api`:
```powershell
cd apps/api
.\.venv\Scripts\alembic.exe upgrade head
```

## Running Backend
```powershell
cd apps/api
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
Swagger docs: `http://localhost:8000/docs`  
Health check: `http://localhost:8000/api/v1/health`

## Running Frontend
```powershell
cd apps/web
npm install
npm run dev
```
Open `http://localhost:3000`.

## Voice Agent Configuration
- Configure `VOICE_PROVIDER=gemini` with `GEMINI_API_KEY` and `GEMINI_LIVE_MODEL` (default `gemini-4-live`), or `VOICE_PROVIDER=openai` with `OPENAI_API_KEY` and `OPENAI_REALTIME_MODEL` in `.env` (backend only).
- `POST /api/v1/voice/session` authenticates the user via JWT, injects server-verified date/timezone context, and returns either the authenticated Gemini Live WebSocket path (`/api/v1/voice/ws`) or a short-lived OpenAI ephemeral credential (`ek_...`).
- Backend voice relay & tool execution: `apps/api/app/services/voice_service.py` and `apps/api/app/services/voice_tools.py`.
- Prompt definition: `apps/web/src/agent/prompts/applymate.system.md` (and `APPLYMATE_SYSTEM_PROMPT` in `voice_service.py`).

## Available Agent Tools
1. `search_applications` (Read)
2. `get_application_summary` (Read)
3. `create_application` (Write)
4. `update_application_status` (Write)
5. `create_follow_up` (Write)
6. `list_follow_ups` (Read)

## API Documentation
Base path: `/api/v1`
- `GET /health`
- `POST /auth/register`, `POST /auth/login`, `GET /auth/me`
- `POST /applications`, `GET /applications`, `GET /applications/{id}`, `PATCH /applications/{id}`, `GET /applications/{id}/events`
- `POST /follow-ups`, `GET /follow-ups`, `GET /follow-ups/{id}`, `PATCH /follow-ups/{id}`
- `GET /dashboard/summary`
- `POST /voice/session`

## Testing
See [docs/testing.md](docs/testing.md).

## Security Considerations
- Permanent `GEMINI_API_KEY` and `OPENAI_API_KEY` never leave the FastAPI backend.
- All user records are isolated by `user_id` derived from the verified JWT, never from LLM arguments.
- Raw voice audio is not persisted in the database or on disk.

## Known Limitations (Version 1)
- Follow-up tasks appear in the web application; email/SMS/push notifications are out of scope for V1.
- Single voice agent without multi-agent handoffs or job-board scraping.

## Future Improvements
- Durable background queue for email/push follow-up reminders.
- Calendar integration and automated multi-turn voice regression benchmarks.
