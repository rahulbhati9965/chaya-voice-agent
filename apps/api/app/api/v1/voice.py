from fastapi import APIRouter, Depends

from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.voice import VoiceSessionResponse
from app.services import voice_service

router = APIRouter(prefix="/voice", tags=["voice"])


@router.post(
    "/session",
    response_model=VoiceSessionResponse,
    summary="Create an ephemeral OpenAI Realtime voice session credential",
)
async def create_voice_session(
    current_user: User = Depends(get_current_user),
) -> VoiceSessionResponse:
    """Authenticate user and mint a short-lived OpenAI Realtime client secret."""
    return await voice_service.create_realtime_voice_session(current_user)
