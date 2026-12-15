# ApplyMate — Comprehensive System Analysis & Pre-Development Blueprint

> **Status:** Pre-Development Analysis & Architecture Specification  
> **Project Type:** Voice-First AI Job Application Management Agent (MVP)  
> **Target Stack:** Next.js (TypeScript, Tailwind CSS) · OpenAI Realtime API & Agents SDK (`@openai/agents`) · WebRTC · FastAPI (Python 3.11+) · SQLAlchemy 2.x · Alembic · PostgreSQL

---

## 1. Executive Summary & Product Philosophy

**ApplyMate** is a multilingual (English, Hindi, Hinglish), voice-first AI agent built for job seekers—especially freshers, students, and active applicants—who apply across LinkedIn, career portals, referrals, and recruiters and struggle to keep manual trackers up to date.

### Core Philosophy
ApplyMate is **not** a passive conversational chatbot; it is an **action-oriented, database-backed voice agent**:
- Every successful interaction produces a verified backend outcome (create, search, update status, create/manage follow-up, or generate a real database-calculated summary).
- **PostgreSQL is the single source of truth.** The LLM never stores state, fabricates records, or reports an operation as successful unless the FastAPI backend commits and confirms it.
- **Confirmation before mutation.** Every write operation summarizes the exact intended change and waits for explicit user confirmation before executing.
- **Honest failure handling.** Database or network failures are surfaced plainly to the user; failed writes are never masked as successes.

---

## 2. Scope Definition (MVP vs. Explicit Non-Goals)

### 2.1 In-Scope for Version 1
1. **Multilingual Voice Conversations:** Natural speech-to-speech interaction in English, Hindi, and Hinglish, switching seamlessly with the user.
2. **Structured Extraction & Clarification:** Extracting company, role, date, status, source, and salary from unstructured speech; asking **one** clarification question at a time for missing or ambiguous fields.
3. **Authenticated Application Management:** Creating, searching/filtering, and updating application statuses with an immutable `application_events` audit trail.
4. **Duplicate Detection & Idempotency:** Detecting likely duplicate applications before creation and preventing duplicate writes on retries.
5. **Follow-Up Task Management:** Creating and listing persistent follow-up tasks visible in the web application (explicitly **not** promising email/SMS/push notifications in V1).
6. **Database-Backed Analytics:** Real-time dashboard and voice summaries computed via SQL queries.
7. **Live Web Interface:** Minimal, polished Next.js dashboard showing live voice session controls, transcript, applications, and follow-up tasks updating immediately when voice tools execute.

### 2.2 Explicitly Out-of-Scope for Version 1
1. Automatic applying on LinkedIn or external job portals.
2. Web scraping of job listings.
3. Sending emails to recruiters or automated email/push reminders.
4. External calendar synchronization (Google Calendar, etc.).
5. PSTN / phone-call support.
6. Animated talking avatars.
7. Resume parsing or predictive job recommendation models.
8. Multi-agent orchestration, microservices, Kafka, Kubernetes, Neo4j, or vector databases.
9. Native mobile apps.

---

## 3. High-Level System Architecture

### 3.1 Architectural Choice: Speech-to-Speech via Realtime API + Modular Monolith
Instead of chaining separate `STT → LLM → TTS` services (which stacks latency, complexity, and interruption-handling bugs), ApplyMate uses a **unified Speech-to-Speech architecture**:
- **OpenAI Realtime API (`WebRTC`)** handles live audio, turn detection, barge-in/interruptions, multilingual speech understanding, and spoken synthesis.
- **OpenAI Agents SDK (`@openai/agents/realtime`)** runs in the browser session, binding the agent instructions and typed Zod function tools.
- **FastAPI Modular Monolith** owns all business logic, JWT authentication, record ownership enforcement, validation, duplicate detection, transactions, and ephemeral OpenAI session credential minting.
- **PostgreSQL** persists users, applications, status history events, follow-ups, and idempotency records.

```mermaid
flowchart TD
    U[User]
    UI[Next.js Voice Interface]
    SDK[OpenAI Agents SDK]
    RT[OpenAI Realtime API]
    TOOL[Agent Function Tools]
    API[FastAPI Backend]
    AUTH[Authentication and Authorization]
    SVC[Application Service Layer]
    DB[(PostgreSQL)]

    U <-->|Live Audio| UI
    UI <--> SDK
    SDK <-->|WebRTC Audio and Events| RT
    RT -->|Function Call| SDK
    SDK -->|Authenticated HTTPS| API
    API --> AUTH
    AUTH --> SVC
    SVC <-->|SQLAlchemy| DB
    API -->|Structured Tool Result| SDK
    SDK -->|Result Context| RT
    RT -->|Spoken Response| U
```

### 3.2 Voice Session Lifecycle
1. User signs in via Next.js (`POST /api/v1/auth/login`) and receives a JWT.
2. User clicks **Start Conversation** on `/voice`; browser requests microphone permission.
3. Frontend calls `POST /api/v1/voice/session` (authenticated with user JWT).
4. FastAPI validates JWT, computes the user's current server timestamp + timezone context, requests a short-lived ephemeral client credential from OpenAI using the server-side `OPENAI_API_KEY`, and returns `{ client_secret, model, server_time, timezone }`.
5. Frontend initializes `RealtimeAgent` + `RealtimeSession` via `@openai/agents/realtime` over WebRTC.
6. During conversation, tool calls execute on the client via thin TypeScript adapters that call FastAPI with the user's JWT and an `Idempotency-Key` (for writes).
7. On **End Conversation**, disconnect, or page unload: microphone tracks stop, WebRTC connection closes, audio playback halts, and session state clears.

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Next.js
    participant BE as FastAPI
    participant OA as OpenAI Realtime
    participant DB as PostgreSQL

    U->>FE: Click Start Voice Session
    FE->>BE: POST /api/v1/voice/session
    BE->>BE: Validate JWT
    BE->>OA: Create ephemeral session credential
    OA-->>BE: Client credential
    BE-->>FE: Short-lived credential + time/tz context
    FE->>OA: Initialize RealtimeSession over WebRTC
    OA-->>FE: Session connected
    U->>OA: Speak naturally
    OA->>FE: Function call
    FE->>BE: Authenticated application request
    BE->>DB: Execute business operation
    DB-->>BE: Database result
    BE-->>FE: Structured response
    FE->>OA: Function result
    OA-->>U: Spoken confirmation
```

---

## 4. Pre-Development Engineering Analysis: Gaps, Risks & Decisions

Before writing code, the specification reveals several critical architectural details and minor internal tensions that we must resolve upfront so implementation stays clean and deterministic:

### 4.1 Tool Inventory vs. System Prompt Responsibilities
- **Observation:** Section 7 defines **6 core tools** (`create_application`, `search_applications`, `update_application_status`, `create_follow_up`, `list_follow_ups`, `get_application_summary`). However, Section 6.2 (System Prompt) and Section 10 (API Contracts) also list *"Update application information"* (`PATCH /applications/{id}`) and *"Mark follow-up tasks complete"* (`PATCH /follow-ups/{id}`).
- **Decision:**
  - Implement all REST endpoints (`PATCH /applications/{id}` and `PATCH /follow-ups/{id}`) in FastAPI during **Phase 3** so the web UI and API tests have full CRUD + completion capability.
  - In **Phase 5**, build and verify the **6 core voice tools first** as specified, keeping the agent's active tool surface tight and reliable.
  - Only add `complete_follow_up` or `update_application` as voice tools *after* the core 6 pass all unit, integration, and voice evaluation tests—or align the system prompt's write-tool section to explicitly reflect the active tool list so the model never attempts to call a non-existent tool.

### 4.2 Idempotency for Write Operations (Section 12.6)
- **Observation:** Section 12.6 requires idempotency keys for write operations (`create_application`, `update_application_status`, `create_follow_up`) to prevent duplicate writes from model retries or flaky networks, yet the initial ERD (Section 8) does not list an idempotency table.
- **Decision:** Add an `idempotency_keys` table (or scoped `(user_id, idempotency_key)` record with `endpoint`, `request_hash`, `response_status`, `response_body`, `expires_at`) in FastAPI middleware/service layer.
  - Every write tool generates a deterministic or per-action UUID `Idempotency-Key` header per confirmed user intent.
  - If the same `(user_id, idempotency_key)` arrives within the window (e.g., 24 hours) with the same payload hash, return the cached response without executing a second DB mutation. If the payload hash differs, return `409 Conflict`.

### 4.3 Ephemeral Realtime Credentials & Model Configurability
- **Observation:** The spec selects `gpt-realtime-2.1-mini` via `OPENAI_REALTIME_MODEL` and uses `@openai/agents/realtime`. OpenAI Realtime endpoint paths and model identifiers evolve across SDK releases.
- **Decision:**
  - Isolate OpenAI session creation inside a dedicated FastAPI service (`app/services/voice_service.py`) behind `POST /api/v1/voice/session`.
  - Keep `OPENAI_REALTIME_MODEL` strictly configurable via environment variables.
  - At the start of Phase 4, verify the installed `@openai/agents` version and the exact OpenAI Realtime client-secret endpoint contract before wiring WebRTC.

### 4.4 Relative Date & Timezone Resolution
- **Observation:** Speech like *"yesterday"*, *"kal"*, or *"after three days"* fails if the model guesses the date from training priors.
- **Decision:**
  - Every user record stores `timezone` (default `Asia/Kolkata`).
  - `POST /api/v1/voice/session` injects the server-derived current local date, day of week, ISO timestamp, and timezone directly into the Realtime session's dynamic instructions.
  - Backend Pydantic schemas validate ISO `YYYY-MM-DD` dates cleanly and reject invalid calendar dates.

### 4.5 Duplicate Application Detection vs. Legitimate Re-Applications
- **Observation:** Users might repeat themselves ("I applied to Monkware yesterday") OR legitimately apply to the same company for a different role or at a later date.
- **Decision:**
  - Store a normalized company key (or query with case-insensitive trimmed matching + `pg_trgm` / `ILIKE` similarity) in `application_repository.py`.
  - Before calling `create_application`, the agent calls `search_applications` for that company.
  - In addition, `POST /api/v1/applications` performs a server-side duplicate check on `(user_id, normalized_company_name, normalized_role_title)` within a configurable window (or exact date match). Unless `allow_duplicate=true` is explicitly passed after user confirmation, the API returns a structured `409` / `duplicate_detected` payload containing the matching candidate(s) so the agent can ask: *"I already found a Python Developer application at Monkware from yesterday. Should I update that one or save a new record?"*

### 4.6 Company Name Transcription Ambiguity & Interruptions
- **Observation:** Speech models frequently mishear Indian/startup names (e.g., `TechNova` → `TechNora`).
- **Decision:**
  - Enforce explicit confirmation with spelled-out / repeated company name and role before any `create_application` call.
  - In the frontend WebRTC hook (`use-voice-session.ts`), track active tool calls and abort/discard unstarted intents if the user interrupts mid-turn; if a write already committed to PostgreSQL, surface the true persisted outcome rather than pretending it rolled back.

### 4.7 Real-Time UI Synchronization
- **Observation:** When a voice tool mutates PostgreSQL, the user expects to see the new application or follow-up immediately in the UI without a manual browser reload.
- **Decision:** Trigger a lightweight event/callback (or shared state invalidation / `onToolSuccess` listener in `use-voice-session.ts`) whenever any write tool completes with `success: true`, immediately refetching `/dashboard/summary`, `/applications`, and `/follow-ups`.

### 4.8 Authentication & Ownership Security
- **Observation:** The LLM must never supply or override `user_id`.
- **Decision:**
  - Use Argon2 (`pwdlib[argon2]` or `argon2-cffi`) for password hashing.
  - Use short-lived JWT Bearer tokens (`Authorization: Bearer <token>`) validated in FastAPI `get_current_user` dependency.
  - Every repository query scopes strictly by `user_id == current_user.id`. Accessing another user's UUID returns `404 Not Found` (preventing ID enumeration).

---

## 5. Database Design (PostgreSQL)

All tables use **UUID primary keys**, **UTC timestamps** (`created_at`, `updated_at`), **separate `DATE` columns** for calendar dates, **foreign keys**, and **`NUMERIC(12, 2)`** (never float) for salaries.

```mermaid
erDiagram
    USERS ||--o{ JOB_APPLICATIONS : owns
    USERS ||--o{ FOLLOW_UP_TASKS : owns
    USERS ||--o{ IDEMPOTENCY_KEYS : owns
    JOB_APPLICATIONS ||--o{ APPLICATION_EVENTS : has
    JOB_APPLICATIONS ||--o{ FOLLOW_UP_TASKS : generates

    USERS {
        uuid id PK
        string email UK
        string password_hash
        string timezone
        timestamp created_at
        timestamp updated_at
    }

    JOB_APPLICATIONS {
        uuid id PK
        uuid user_id FK
        string company_name
        string company_name_normalized
        string role_title
        string status
        date application_date
        string source
        numeric salary_amount
        string salary_currency
        string salary_period
        string job_url
        string location
        text notes
        timestamp created_at
        timestamp updated_at
    }

    APPLICATION_EVENTS {
        uuid id PK
        uuid application_id FK
        string event_type
        string old_value
        string new_value
        text description
        timestamp created_at
    }

    FOLLOW_UP_TASKS {
        uuid id PK
        uuid user_id FK
        uuid application_id FK
        string title
        date due_date
        string status
        text notes
        timestamp completed_at
        timestamp created_at
        timestamp updated_at
    }

    IDEMPOTENCY_KEYS {
        uuid id PK
        uuid user_id FK
        string key
        string endpoint
        string request_hash
        integer response_status
        jsonb response_body
        timestamp created_at
        timestamp expires_at
    }
```

### Allowed Enums (Enforced via Pydantic + DB Check Constraints)
- **Application Status:** `interested`, `applied`, `assessment`, `interview`, `offer`, `rejected`, `withdrawn`
- **Follow-up Status:** `pending`, `completed`, `cancelled`
- **Salary Period:** `monthly`, `yearly`, `hourly` (or `null` when unspecified)

### Key Indexes
- `users`: unique index on `email`
- `job_applications`: `(user_id)`, `(user_id, status)`, `(user_id, application_date)`, `(user_id, company_name_normalized)`
- `application_events`: `(application_id, created_at)`
- `follow_up_tasks`: `(user_id, due_date)`, `(user_id, status)`, `(application_id)`
- `idempotency_keys`: unique `(user_id, key, endpoint)`

---

## 6. Backend Architecture & API Contracts (`/api/v1`)

### 6.1 Layering Rule (Modular Monolith)
```text
API Router (FastAPI)
    ↓ Auth Dependency (JWT → current_user)
    ↓ Pydantic Request Validation
Service Layer (Business logic, duplicate checks, transactions, events)
    ↓
Repository Layer (Parameterized SQLAlchemy 2.x queries scoped to user_id)
    ↓
PostgreSQL
```
*Strict rule:* API routers must contain **zero** raw SQLAlchemy queries or business logic; services own multi-table transactions (e.g., creating `job_application` + initial `application_event` atomically).

### 6.2 Endpoints Summary

| Domain | Method & Path | Purpose | Auth |
|---|---|---|---|
| **Health** | `GET /api/v1/health` | Liveness & DB connectivity check | Public |
| **Auth** | `POST /api/v1/auth/register` | Create user (`Asia/Kolkata` default) | Public |
| **Auth** | `POST /api/v1/auth/login` | Verify Argon2 hash, issue JWT | Public |
| **Auth** | `GET /api/v1/auth/me` | Return current user profile & timezone | Bearer JWT |
| **Applications** | `POST /api/v1/applications` | Create application + event (supports `Idempotency-Key` & duplicate check) | Bearer JWT |
| **Applications** | `GET /api/v1/applications` | Search/filter (`status`, `company_name`, `role_title`, `from_date`, `to_date`, `limit`, `offset`) | Bearer JWT |
| **Applications** | `GET /api/v1/applications/{id}` | Get single application (ownership enforced) | Bearer JWT |
| **Applications** | `PATCH /api/v1/applications/{id}` | Update fields/status + record `application_event` | Bearer JWT |
| **Applications** | `GET /api/v1/applications/{id}/events` | Retrieve audit history for an application | Bearer JWT |
| **Follow-ups** | `POST /api/v1/follow-ups` | Create follow-up linked to owned application (`Idempotency-Key`) | Bearer JWT |
| **Follow-ups** | `GET /api/v1/follow-ups` | List tasks (`status`, `due_before`, `limit`) joined with company & role | Bearer JWT |
| **Follow-ups** | `GET /api/v1/follow-ups/{id}` | Get single follow-up | Bearer JWT |
| **Follow-ups** | `PATCH /api/v1/follow-ups/{id}` | Complete/cancel/edit follow-up (`completed_at` set in UTC) | Bearer JWT |
| **Dashboard** | `GET /api/v1/dashboard/summary` | SQL-aggregated counts by status + upcoming & overdue follow-ups | Bearer JWT |
| **Voice** | `POST /api/v1/voice/session` | Mint short-lived OpenAI Realtime client credential + return date/tz context | Bearer JWT |

---

## 7. Voice Agent Design & Tool Contracts

### 7.1 Persona & Multilingual Prompt
- **Prompt file:** `apps/web/src/agent/prompts/applymate.system.md`
- **Persona:** Friendly, professional, concise, supportive job-search coordinator. Never overly verbose on voice; asks **only one** clarification question per turn.
- **Languages:** English, Hindi, and Hinglish. Mirrors the user's language naturally without forcing formal English.
- **Safety Rules:**
  - Read tools execute immediately when intent & parameters are clear.
  - Write tools require summarizing the exact change and waiting for explicit affirmative confirmation.
  - Never fabricate company names, numbers, dates, or tool results.

### 7.2 Initial 6 Agent Tools (TypeScript + Zod)

Each tool in `apps/web/src/agent/tools/` is a thin adapter over `api-client.ts` with typed responses, timeout handling, JWT auth header injection from session context, and `Idempotency-Key` headers for writes:

1. **`search_applications`** *(Read)*
   - Params: `company_name?`, `role_title?`, `status?`, `from_date?`, `to_date?`, `limit (1..20, default 10)`
   - Calls: `GET /api/v1/applications`
2. **`get_application_summary`** *(Read)*
   - Params: none
   - Calls: `GET /api/v1/dashboard/summary`
3. **`create_application`** *(Write — requires prior confirmation + duplicate check)*
   - Params: `company_name`, `role_title`, `application_date (YYYY-MM-DD)`, `status (default "applied")`, `source?`, `salary_amount?`, `salary_currency?`, `salary_period?`, `location?`, `job_url?`, `notes?`, `allow_duplicate?`
   - Calls: `POST /api/v1/applications`
4. **`update_application_status`** *(Write — requires prior confirmation)*
   - Params: `application_id (UUID)`, `new_status (enum)`
   - Calls: `PATCH /api/v1/applications/{application_id}`
5. **`create_follow_up`** *(Write — requires prior confirmation)*
   - Params: `application_id (UUID)`, `title`, `due_date (YYYY-MM-DD)`, `notes?`
   - Calls: `POST /api/v1/follow-ups`
6. **`list_follow_ups`** *(Read)*
   - Params: `status? ("pending" | "completed" | "cancelled")`, `limit (1..20, default 10)`
   - Calls: `GET /api/v1/follow-ups`

---

## 8. Repository Structure Blueprint

```text
applymate/
├── apps/
│   ├── api/
│   │   ├── app/
│   │   │   ├── main.py
│   │   │   ├── core/          # config.py, security.py, database.py, exceptions.py
│   │   │   ├── models/        # user.py, job_application.py, application_event.py, follow_up.py, idempotency_key.py
│   │   │   ├── schemas/       # auth.py, application.py, application_event.py, follow_up.py, dashboard.py, voice.py
│   │   │   ├── repositories/  # application_repository.py, follow_up_repository.py, user_repository.py
│   │   │   ├── services/      # auth_service.py, application_service.py, follow_up_service.py, analytics_service.py, voice_service.py
│   │   │   ├── api/v1/        # health.py, auth.py, applications.py, follow_ups.py, dashboard.py, voice.py
│   │   │   └── dependencies/  # auth.py, database.py
│   │   ├── migrations/        # Alembic migrations
│   │   ├── tests/             # Pytest unit + integration suites
│   │   ├── alembic.ini
│   │   ├── requirements.txt
│   │   └── Dockerfile
│   └── web/
│       ├── app/               # login/, register/, dashboard/, applications/, follow-ups/, voice/
│       ├── components/        # voice/, dashboard/, applications/, layout/
│       ├── src/agent/
│       │   ├── applymate.agent.ts
│       │   ├── tools/         # 6 tool adapters
│       │   └── prompts/       # applymate.system.md
│       ├── lib/               # api-client.ts, auth.ts, utils.ts
│       ├── hooks/             # use-voice-session.ts
│       └── package.json
├── docs/
│   ├── applymate-analysis-and-blueprint.md  (this document)
│   ├── architecture.md
│   ├── api-contracts.md
│   ├── database-design.md
│   ├── testing.md
│   └── failure-log.md
├── .env.example
├── docker-compose.yml
├── README.md
└── .gitignore
```

---

## 9. Security, Privacy & Observability Baseline

- **Zero Secrets in Frontend:** `OPENAI_API_KEY`, `JWT_SECRET_KEY`, `APP_SECRET_KEY`, and `DATABASE_URL` live strictly in backend env vars (never `NEXT_PUBLIC_*`).
- **Ephemeral Credentials Only:** Frontend receives only short-lived Realtime session credentials from `POST /api/v1/voice/session`.
- **Rate Limiting:** Apply per-IP / per-user rate limits on `/auth/*` and `/voice/session` to protect against abuse and OpenAI quota exhaustion.
- **Strict CORS:** Allow only configured origins (`CORS_ORIGINS`, e.g., `http://localhost:3000` in dev, Vercel domain in prod).
- **No Raw Audio Storage:** Voice audio is streamed ephemerally over WebRTC to OpenAI and is not stored on disk or in the database.
- **Clean Logging:** Structured logs include request IDs, latencies, and error codes—never JWTs, passwords, API keys, or sensitive user payloads.
- **SQL Injection Prevention:** Exclusively parameterized SQLAlchemy 2.x queries; never execute model-supplied SQL.

---

## 10. Phased Implementation Roadmap & Acceptance Gates

| Phase | Focus | Key Deliverables | Acceptance Gate |
|---|---|---|---|
| **Phase 1** | Foundation | Monorepo, Next.js, FastAPI, PostgreSQL, SQLAlchemy, Alembic, Docker Compose, `.env.example`, `/health` | Frontend starts, API starts, DB connects, initial migration runs |
| **Phase 2** | Auth & Models | Register, login, JWT, Argon2, all DB models & migrations, `get_current_user` | Cross-user data access returns `404`; auth tests pass |
| **Phase 3** | Core APIs | Applications CRUD + duplicate check + events, Follow-ups CRUD, Dashboard summary, Idempotency | All operations verified via Pytest + Swagger without voice |
| **Phase 4** | Basic Voice Agent | `@openai/agents/realtime`, `applymate.system.md`, `POST /voice/session`, WebRTC hook, mic permissions, disconnect cleanup | Multi-turn EN/HI/Hinglish speech works; interruptions & cleanup work |
| **Phase 5** | Function Calling | Wire 6 tools incrementally (`search` → `summary` → `create` → `update_status` → `create_follow_up` → `list_follow_ups`) | Every tool verified standalone & over live voice with confirmation |
| **Phase 6** | Dashboard Sync | Dashboard, Applications, Follow-ups pages with loading/empty/error states + instant refresh after voice tool writes | Voice mutations appear immediately in dashboard & lists |
| **Phase 7** | Testing & Evaluation | Pytest suite, Vitest/Playwright tests, 10 voice scenarios, real second-user human test, `docs/failure-log.md` | Genuine human feedback & failures logged, fixed, regression-tested |
| **Phase 8** | Deployment & Demo | Vercel (Next.js) + Render (FastAPI Docker) + Managed Postgres, HTTPS, README, `<5 min` demo video, submission note | Public demo works end-to-end; all acceptance boxes checked |

---

## 11. Testing, Evaluation & Failure Log Plan

### 11.1 Automated Testing
- **Backend (Pytest):**
  - Unit tests: salary validation, status enum validation, date parsing, company normalization, duplicate detection logic, idempotency hashing.
  - Integration tests (against PostgreSQL): user isolation (User A cannot read/patch User B's records), transactional event creation on status updates, follow-up creation/listing, dashboard SQL counts.
- **Frontend (Vitest / Playwright):**
  - Tool parameter validation & error handling, API client timeout/401/409 handling, login/dashboard/applications rendering states.

### 11.2 Voice Evaluation Matrix (10 Core Scenarios)
1. Basic creation (`"I applied at ABC for Python Developer"`)
2. Hinglish (`"Maine ABC mein apply kiya"`)
3. Missing field (`"I applied for a developer role"` → asks for company)
4. Relative date (`"I applied yesterday"` → resolves against `Asia/Kolkata`)
5. Lookup (`"Show my interviews"` → returns exact DB rows)
6. Status update (`"I cleared the first round"` → confirms then updates + creates event)
7. Follow-up (`"Remind me in three days"` → creates pending follow-up)
8. Duplicate handling (`"Add the same application again"` → flags match & asks)
9. Correction/interruption (`"I meant ABC, not ABD"` → discards stale intent)
10. Backend failure (DB offline → agent states failure honestly, no hallucinated success)

### 11.3 Quantitative Targets (To Measure, Not Assume)
- Application creation correctness: **≥ 95%** on controlled tests
- Correct tool selection: **≥ 95%** on test scenarios
- Unauthorized cross-user access: **0** successful operations
- Duplicate writes for identical idempotency keys: **0**
- Verified backend backing for claimed successes: **100%**
- Voice response latency target: **< 2s** end-of-speech to first useful spoken response (report actual measured median and p95)

### 11.4 Mandatory Human Testing & Failure Log
- At least **one external real person** tests ApplyMate with an open-ended prompt (*"Tell ApplyMate about a job application you recently submitted. Then ask it what your next action should be."*) without scripted phrases.
- Real failures encountered during testing are documented chronologically in `docs/failure-log.md` (with Date, Scenario, Expected vs. Actual, Root Cause, Fix, Regression Test, Status). No fabricated entries.

---

## 12. 1,000-User Scaling Readiness (Without Over-Engineering MVP)

The MVP architecture deliberately avoids premature complexity while keeping clean seams for growth to ~1,000 users:
- **Backend:** Run multiple stateless FastAPI workers behind a load balancer; configure PostgreSQL connection pooling (e.g., PgBouncer / SQLAlchemy pool tuning) and pagination on all list endpoints.
- **Voice Sessions:** Enforce concurrent session limits and audio usage quotas per account; track session expiration and clean WebRTC teardown.
- **Background Notifications (Future):** When email/push reminders are added post-V1, introduce a durable job queue (e.g., Celery + Redis or DB-backed worker) with idempotent delivery and exponential backoff.
- **Observability:** Add request IDs, session IDs, tool latency metrics, and OpenAI usage tracking without logging credentials or private user data.

---

## 13. Pre-Development Checklist (Ready for Phase 1)

- [x] Product vision, user journeys, and V1 non-goals analyzed
- [x] Speech-to-speech Realtime WebRTC + FastAPI modular monolith architecture locked
- [x] Tool inventory vs. system prompt scope reconciled
- [x] Database schema enhanced with `company_name_normalized` and `idempotency_keys`
- [x] Security, timezone, duplicate-handling, and failure-honesty requirements defined
- [ ] **Next Step (Phase 1):** Initialize repository scaffolding (`apps/api`, `apps/web`, `docker-compose.yml`, `.env.example`, `.gitignore`, health endpoint, and initial Alembic setup).
