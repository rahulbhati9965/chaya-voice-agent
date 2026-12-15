# ApplyMate Database Design

Managed via SQLAlchemy 2.x models in `apps/api/app/models/` and Alembic migrations in `apps/api/migrations/`.

## Tables
- `users`: UUID PK, unique lowercase `email`, Argon2 `password_hash`, IANA `timezone` (default `Asia/Kolkata`), UTC timestamps.
- `job_applications`: UUID PK, `user_id` FK, `company_name`, `company_name_normalized`, `role_title`, `status` check-constrained (`interested`, `applied`, `assessment`, `interview`, `offer`, `rejected`, `withdrawn`), `application_date` (`DATE`), `source`, `salary_amount` (`NUMERIC(12,2)`), `salary_currency`, `salary_period` (`monthly`, `yearly`, `hourly`), `job_url`, `location`, `notes`, UTC timestamps.
- `application_events`: UUID PK, `application_id` FK, `event_type`, `old_value`, `new_value`, `description`, `created_at` (UTC).
- `follow_up_tasks`: UUID PK, `user_id` FK, `application_id` FK, `title`, `due_date` (`DATE`), `status` check-constrained (`pending`, `completed`, `cancelled`), `notes`, `completed_at` (UTC), UTC timestamps.
- `idempotency_keys`: UUID PK, `user_id` FK, unique `(user_id, key, endpoint)`, `request_hash`, `response_status`, `response_body` (`JSON`), `expires_at` (UTC).
