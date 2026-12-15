# ApplyMate System Architecture

For the complete pre-development analysis, roadmap, and security baseline, see [applymate-analysis-and-blueprint.md](applymate-analysis-and-blueprint.md).

## Architectural Pattern
- **Voice Layer:** Speech-to-speech via OpenAI Realtime API (`@openai/agents/realtime`) over browser WebRTC.
- **Frontend:** Next.js 15 (App Router, TypeScript, Tailwind CSS) hosting authentication, voice UI, dashboard, applications table, and follow-up views.
- **Backend:** FastAPI modular monolith (`routers → schemas → services → repositories → SQLAlchemy 2.x → PostgreSQL`).
- **Database:** PostgreSQL as the single source of truth for users, applications, immutable audit events, follow-up tasks, and write idempotency records.

## Security Boundaries
1. `OPENAI_API_KEY` stays strictly on the FastAPI backend.
2. `POST /api/v1/voice/session` authenticates the user via JWT and mints a short-lived client secret (`ek_...`) with server-verified date/timezone context.
3. Every application, follow-up, and analytics query is scoped by `user_id` derived from the verified JWT—never from LLM arguments.
