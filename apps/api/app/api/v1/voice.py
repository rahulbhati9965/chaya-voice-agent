from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, Query, WebSocket, status
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.dependencies.auth import get_current_user
from app.dependencies.database import get_db
from app.models.user import User
from app.repositories import user_repository
from app.schemas.voice import VoiceSessionResponse
from app.services import voice_service

router = APIRouter(prefix="/voice", tags=["voice"])


@router.post(
    "/session",
    response_model=VoiceSessionResponse,
    summary="Initialize a voice session (Gemini Live or OpenAI Realtime)",
)
async def create_voice_session(
    current_user: User = Depends(get_current_user),
) -> VoiceSessionResponse:
    """Authenticate user and return voice session connection parameters."""
    return await voice_service.create_realtime_voice_session(current_user)


@router.websocket("/ws")
async def voice_websocket(
    websocket: WebSocket,
    token: str = Query(...),
    db: Session = Depends(get_db),
) -> None:
    """Authenticated WebSocket relay between browser audio and Gemini Live API."""
    try:
        payload = decode_access_token(token)
        subject = payload.get("sub")
        user_id = UUID(str(subject))
    except (jwt.PyJWTError, ValueError):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    user = user_repository.get_user_by_id(db, user_id)
    if user is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()
    await voice_service.run_gemini_live_bridge(websocket, user)
