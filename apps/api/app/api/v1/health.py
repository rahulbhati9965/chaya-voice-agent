from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.dependencies.database import get_db

router = APIRouter(tags=["health"])


@router.get("/health", summary="API and PostgreSQL health check")
def health_check(db: Session = Depends(get_db)) -> dict[str, str]:
    """Verify API availability and live database connectivity."""
    settings = get_settings()
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection failed.",
        ) from exc

    return {
        "status": "ok",
        "database": "connected",
        "environment": settings.app_env,
    }
