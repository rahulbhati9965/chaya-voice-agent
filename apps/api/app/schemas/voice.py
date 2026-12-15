from pydantic import BaseModel


class VoiceSessionResponse(BaseModel):
    """Voice session initialization response (Gemini Live WS or OpenAI ephemeral credential)."""

    provider: str
    client_secret: str | None = None
    ws_path: str | None = None
    expires_at: int | None = None
    model: str
    timezone: str
    current_date: str
    current_datetime_iso: str
    weekday: str
