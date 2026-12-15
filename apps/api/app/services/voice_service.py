from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
from fastapi import status

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.models.user import User
from app.schemas.voice import VoiceSessionResponse

OPENAI_CLIENT_SECRETS_URL = "https://api.openai.com/v1/realtime/client_secrets"


async def create_realtime_voice_session(user: User) -> VoiceSessionResponse:
    """Mint a short-lived OpenAI Realtime client secret for the authenticated user."""
    settings = get_settings()
    if not settings.openai_api_key.strip():
        raise AppError(
            "Voice service is not configured yet: OPENAI_API_KEY is missing on the server.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="voice_not_configured",
        )

    payload = {
        "expires_after": {"anchor": "created_at", "seconds": 600},
        "session": {
            "type": "realtime",
            "model": settings.openai_realtime_model,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                OPENAI_CLIENT_SECRETS_URL,
                headers={
                    "Authorization": f"Bearer {settings.openai_api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
    except httpx.HTTPError as exc:
        raise AppError(
            "Failed to reach OpenAI Realtime service.",
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="voice_upstream_unreachable",
        ) from exc

    if response.status_code >= 400:
        raise AppError(
            "OpenAI Realtime session creation was rejected.",
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="voice_upstream_error",
            details={"upstream_status": response.status_code},
        )

    data = response.json()
    client_secret = data.get("value") or (data.get("client_secret") or {}).get("value")
    expires_at = data.get("expires_at") or (data.get("client_secret") or {}).get("expires_at")

    if not client_secret:
        raise AppError(
            "OpenAI Realtime response did not contain a client secret.",
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="voice_invalid_response",
        )

    user_tz = ZoneInfo(user.timezone)
    now_local = datetime.now(user_tz)

    return VoiceSessionResponse(
        client_secret=client_secret,
        expires_at=expires_at,
        model=settings.openai_realtime_model,
        timezone=user.timezone,
        current_date=now_local.date().isoformat(),
        current_datetime_iso=now_local.isoformat(),
        weekday=now_local.strftime("%A"),
    )
