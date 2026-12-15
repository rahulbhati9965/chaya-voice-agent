from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


def normalize_email(email: str) -> str:
    """Normalize email addresses consistently for lookup and storage."""
    return email.strip().lower()


def get_user_by_id(db: Session, user_id: UUID) -> User | None:
    """Fetch a user by primary UUID."""
    return db.get(User, user_id)


def get_user_by_email(db: Session, email: str) -> User | None:
    """Fetch a user by normalized email address."""
    normalized = normalize_email(email)
    stmt = select(User).where(User.email == normalized)
    return db.scalar(stmt)


def create_user(
    db: Session,
    *,
    email: str,
    password_hash: str,
    timezone: str = "Asia/Kolkata",
) -> User:
    """Persist a new user row inside the current transaction."""
    user = User(
        email=normalize_email(email),
        password_hash=password_hash,
        timezone=timezone,
    )
    db.add(user)
    db.flush()
    db.refresh(user)
    return user
