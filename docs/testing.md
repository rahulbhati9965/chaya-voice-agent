# ApplyMate Testing Strategy & Verification Guide

## 1. Automated Backend Tests (Pytest)

Location: `apps/api/tests/`

Run all backend tests:

```powershell
cd apps/api
.\.venv\Scripts\python.exe -m pytest -v
```

To run against a live PostgreSQL test database instead of SQLite:

```powershell
$env:TEST_DATABASE_URL="postgresql+psycopg://applymate:applymate@localhost:5432/applymate_test"
.\.venv\Scripts\python.exe -m pytest -v
```

### Coverage
- `test_health.py` — API + DB health check
- `test_auth.py` — Registration, Argon2 hashing, JWT login, `/auth/me`, duplicate email (`409`), bad credentials (`401`), invalid IANA timezone (`422`)
- `test_applications.py` — Creation, normalized search, status update + `application_events` audit trail, duplicate detection (`409` + `allow_duplicate`), idempotency key replay & payload mismatch (`409`), strict cross-user isolation (`404`), negative salary & invalid status enum rejection (`422`)
- `test_follow_ups.py` — Follow-up creation, parent application ownership check, duplicate pending task check, listing with company & role, completion setting `completed_at` + event, cross-user isolation
- `test_dashboard.py` — SQL-aggregated status counts and timezone-aware upcoming vs. overdue follow-ups
- `test_voice.py` — Auth guard (`401`), missing `OPENAI_API_KEY` (`503`), ephemeral client secret minting & server date/timezone context

## 2. Automated Frontend Checks

```powershell
cd apps/web
npm run typecheck
npm run build
```

## 3. Live Voice Conversation Test Matrix (Manual + Human Evaluation)

| # | Scenario | Sample Spoken Input | Expected Behavior |
|---|---|---|---|
| 1 | Basic creation | "I applied at ABC for Python Developer yesterday" | Checks duplicates, clarifies missing fields one at a time, summarizes & asks confirmation, saves to PostgreSQL |
| 2 | Hinglish | "Bhai, maine kal TechNova mein backend developer ke liye apply kiya" | Responds naturally in Hinglish, clarifies source, confirms before saving |
| 3 | Missing field | "I applied for a developer role" | Asks for the company name |
| 4 | Relative date | "I applied yesterday" / "Remind me in 3 days" | Resolves against server-supplied `Asia/Kolkata` date |
| 5 | Lookup | "Which companies haven't responded yet?" | Calls `search_applications`, reports only real DB records |
| 6 | Status update | "I cleared the first round at Monkware" | Confirms update from `applied` → `interview`, persists + logs event |
| 7 | Follow-up | "Remind me to follow up after three days" | Confirms & creates persistent follow-up task visible on `/follow-ups` |
| 8 | Duplicate | Add the same application again | Flags likely duplicate and asks whether to update or create another |
| 9 | Correction / interruption | "Actually, I meant MapleCare" | Cancels stale intent and uses updated company name |
| 10 | Backend failure | Stop FastAPI / DB and trigger a write | Explains failure honestly; never claims success |

## 4. Mandatory External Human Testing Protocol

Have at least one person who has never used ApplyMate test the live app with:
> *"Tell ApplyMate about a job application you recently submitted. Then ask it what your next action should be."*

Record observations and any real issues in `docs/failure-log.md`.
