from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.repositories import user_repository
from app.schemas.auth import LoginRequest, RegisterRequest


def register_user(db: Session, payload: RegisterRequest) -> tuple[User, str]:
    """Register a new user and issue an initial JWT access token."""
    existing = user_repository.get_user_by_email(db, payload.email)
    if existing is not None:
        raise ConflictError("An account with this email already exists.")

    hashed = hash_password(payload.password)
    user = user_repository.create_user(
        db,
        email=payload.email,
        password_hash=hashed,
        timezone=payload.timezone,
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(subject=str(user.id))
    return user, token


def authenticate_user(db: Session, payload: LoginRequest) -> tuple[User, str]:
    """Verify credentials and return the authenticated user plus JWT."""
    user = user_repository.get_user_by_email(db, payload.email)
    if user is None or not verify_password(payload.password, user.password_hash):
        raise UnauthorizedError("Invalid email or password.")

    token = create_access_token(subject=str(user.id))
    return user, token
