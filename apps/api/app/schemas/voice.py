from pydantic import BaseModel


class VoiceSessionResponse(BaseModel):
    """Short-lived OpenAI Realtime session credential and server time context."""

    client_secret: str
    expires_at: int | None = None
    model: str
    timezone: str
    current_date: str
    current_datetime_iso: str
    weekday: str
