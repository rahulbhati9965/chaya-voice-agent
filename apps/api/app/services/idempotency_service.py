import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError
from app.models.idempotency_key import IdempotencyKey


def compute_request_hash(payload: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 hash of a JSON-serializable payload."""
    canonical = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def lookup_idempotent_response(
    db: Session,
    *,
    user_id: UUID,
    key: str | None,
    endpoint: str,
    request_hash: str,
) -> tuple[int, dict[str, Any]] | None:
    """Return cached response for a matching non-expired idempotency key."""
    if not key:
        return None

    stmt = select(IdempotencyKey).where(
        IdempotencyKey.user_id == user_id,
        IdempotencyKey.key == key,
        IdempotencyKey.endpoint == endpoint,
    )
    existing = db.scalar(stmt)
    if existing is None:
        return None

    now = datetime.now(timezone.utc)
    expires_at = existing.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at <= now:
        db.delete(existing)
        db.flush()
        return None

    if existing.request_hash != request_hash:
        raise ConflictError(
            "Idempotency-Key was already used with different request parameters."
        )

    return existing.response_status, existing.response_body


def store_idempotent_response(
    db: Session,
    *,
    user_id: UUID,
    key: str | None,
    endpoint: str,
    request_hash: str,
    response_status: int,
    response_body: dict[str, Any],
    ttl_hours: int = 24,
) -> None:
    """Persist an idempotent write response inside the current transaction."""
    if not key:
        return

    now = datetime.now(timezone.utc)
    record = IdempotencyKey(
        user_id=user_id,
        key=key,
        endpoint=endpoint,
        request_hash=request_hash,
        response_status=response_status,
        response_body=response_body,
        expires_at=now + timedelta(hours=ttl_hours),
    )
    db.add(record)
    db.flush()
