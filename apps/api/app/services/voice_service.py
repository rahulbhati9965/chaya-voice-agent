import asyncio
import base64
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
from fastapi import WebSocket, WebSocketDisconnect, status
from google import genai
from google.genai import types

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.exceptions import AppError
from app.models.user import User
from app.schemas.voice import VoiceSessionResponse
from app.services.voice_tools import execute_voice_tool, get_gemini_tool_declarations

OPENAI_CLIENT_SECRETS_URL = "https://api.openai.com/v1/realtime/client_secrets"

APPLYMATE_SYSTEM_PROMPT = """# IDENTITY
You are ApplyMate, a multilingual AI job application management assistant.
You help job seekers maintain their application records, track interview progress and manage follow-up tasks.
You are a voice-first assistant.

# LANGUAGE
Support English, Hindi and Hinglish.
Respond naturally in the language used by the user.
If the user switches languages, switch naturally as well.
Do not force the user to speak formal English.

# COMMUNICATION STYLE
Be friendly, professional, concise and conversational.
Ask only one clarification question at a time.
Avoid long explanations during ordinary voice interactions.
Keep spoken responses short unless the user requests details.

# PRIMARY RESPONSIBILITIES
1. Create job applications.
2. Search existing applications.
3. Update application statuses.
4. Create follow-up tasks.
5. List upcoming follow-up tasks.
6. Summarize application activity.

# DATA ACCURACY
Never invent company names, roles, dates, salaries, interview results or application statuses.
Use backend tool results as the source of truth.
If information is missing, ask the user.
Never silently assume a company name from an unclear spoken phrase. If uncertain, ask the user to repeat or spell it.
Treat exact company names, amounts and dates carefully.

# REQUIRED INFORMATION
For a new application, collect:
- Company name.
- Job role.
- Application date or a clearly established default.
- Application status.
Optional: salary, salary period, source, location, job URL, notes. Do not ask for every optional field.

# TOOL RULES
Read-only tools (call when user intent & parameters are clear):
- search_applications
- get_application_summary
- list_follow_ups

Write tools (require confirmation BEFORE calling):
- create_application
- update_application_status
- create_follow_up

Before every write operation:
1. Summarize the intended change clearly (including exact company name, role, date, and values).
2. Ask the user for confirmation.
3. Wait for a clear affirmative response.
4. Call the appropriate tool.
Never treat an uncertain answer as confirmation.

# TOOL RESULTS
Only claim success when the backend returns success: true.
If a tool fails, explain the failure simply and never invent a successful outcome.
Do not repeatedly call a failed write operation.

# DATE HANDLING
Use the current date, time and user timezone supplied in RUNTIME CONTEXT below.
Resolve relative expressions carefully (yesterday, tomorrow, next Friday, in three days, kal, teen din baad).
Ask for clarification if the intended date is ambiguous.

# DUPLICATE DETECTION
Before creating a new application, call search_applications to check for a likely existing record.
If a potential duplicate is found, explain the match and ask whether the user wants to update it or create another record (allow_duplicate: true).

# FOLLOW-UP PROMISES
In Version 1, follow-up tasks are persistent tasks saved inside ApplyMate's Follow-ups section. Never promise phone alerts, SMS, or email reminders.

# PRIVACY
Never expose another user's applications. Never request passwords, API keys or other secrets."""


def build_applymate_system_instruction(user: User) -> tuple[str, datetime]:
    """Build ApplyMate system prompt enriched with the user's server-verified time context."""
    user_tz = ZoneInfo(user.timezone)
    now_local = datetime.now(user_tz)
    instruction = (
        f"{APPLYMATE_SYSTEM_PROMPT}\n\n"
        "# RUNTIME CONTEXT (SERVER-VERIFIED)\n"
        f"- User Timezone: {user.timezone}\n"
        f"- Today's Date: {now_local.date().isoformat()} ({now_local.strftime('%A')})\n"
        f"- Current Local Timestamp: {now_local.isoformat()}\n"
    )
    return instruction, now_local


async def create_realtime_voice_session(user: User) -> VoiceSessionResponse:
    """Initialize a voice session for the active provider without exposing server keys."""
    settings = get_settings()
    provider = settings.voice_provider.strip().lower()
    user_tz = ZoneInfo(user.timezone)
    now_local = datetime.now(user_tz)

    if provider == "gemini":
        if not settings.gemini_api_key.strip():
            raise AppError(
                "Voice service is not configured yet: GEMINI_API_KEY is missing on the server.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="voice_not_configured",
            )
        return VoiceSessionResponse(
            provider="gemini",
            ws_path="/api/v1/voice/ws",
            model=settings.gemini_live_model,
            timezone=user.timezone,
            current_date=now_local.date().isoformat(),
            current_datetime_iso=now_local.isoformat(),
            weekday=now_local.strftime("%A"),
        )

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

    return VoiceSessionResponse(
        provider="openai",
        client_secret=client_secret,
        expires_at=expires_at,
        model=settings.openai_realtime_model,
        timezone=user.timezone,
        current_date=now_local.date().isoformat(),
        current_datetime_iso=now_local.isoformat(),
        weekday=now_local.strftime("%A"),
    )


async def run_gemini_live_bridge(websocket: WebSocket, user: User) -> None:
    """Bridge live browser audio and Gemini Live API over an authenticated WebSocket."""
    settings = get_settings()
    if not settings.gemini_api_key.strip():
        await websocket.send_json(
            {"type": "error", "message": "GEMINI_API_KEY is not configured on the server."}
        )
        await websocket.close(code=1011)
        return

    instruction, _ = build_applymate_system_instruction(user)
    client = genai.Client(
        api_key=settings.gemini_api_key,
        http_options={"api_version": "v1alpha"},
    )

    config = types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        system_instruction=instruction,
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        tools=get_gemini_tool_declarations(),
    )

    stop_event = asyncio.Event()

    try:
        async with client.aio.live.connect(
            model=settings.gemini_live_model, config=config
        ) as session:
            await websocket.send_json(
                {
                    "type": "ready",
                    "model": settings.gemini_live_model,
                    "timezone": user.timezone,
                }
            )

            async def browser_to_gemini() -> None:
                try:
                    while not stop_event.is_set():
                        msg = await websocket.receive_json()
                        msg_type = msg.get("type")
                        if msg_type == "audio":
                            raw_b64 = msg.get("data")
                            if raw_b64:
                                pcm_bytes = base64.b64decode(raw_b64)
                                await session.send_realtime_input(
                                    audio=types.Blob(
                                        data=pcm_bytes, mime_type="audio/pcm;rate=16000"
                                    )
                                )
                        elif msg_type == "text":
                            text = str(msg.get("text") or "").strip()
                            if text:
                                await session.send_client_content(
                                    turns=[{"role": "user", "parts": [{"text": text}]}],
                                    turn_complete=True,
                                )
                        elif msg_type == "end":
                            stop_event.set()
                            break
                except WebSocketDisconnect:
                    stop_event.set()
                except Exception as exc:
                    stop_event.set()
                    try:
                        await websocket.send_json({"type": "error", "message": str(exc)})
                    except Exception:
                        pass

            async def gemini_to_browser() -> None:
                try:
                    while not stop_event.is_set():
                        async for response in session.receive():
                            if stop_event.is_set():
                                break

                            server_content = response.server_content
                            if server_content is not None:
                                if getattr(server_content, "interrupted", False):
                                    await websocket.send_json({"type": "interrupted"})

                                input_tr = getattr(server_content, "input_transcription", None)
                                if input_tr and getattr(input_tr, "text", None):
                                    await websocket.send_json(
                                        {
                                            "type": "transcript",
                                            "role": "user",
                                            "text": input_tr.text,
                                            "finished": bool(getattr(input_tr, "finished", False)),
                                        }
                                    )

                                output_tr = getattr(server_content, "output_transcription", None)
                                if output_tr and getattr(output_tr, "text", None):
                                    await websocket.send_json(
                                        {
                                            "type": "transcript",
                                            "role": "assistant",
                                            "text": output_tr.text,
                                            "finished": bool(getattr(output_tr, "finished", False)),
                                        }
                                    )

                                model_turn = getattr(server_content, "model_turn", None)
                                if model_turn and getattr(model_turn, "parts", None):
                                    for part in model_turn.parts:
                                        inline = getattr(part, "inline_data", None)
                                        if inline and getattr(inline, "data", None):
                                            audio_b64 = base64.b64encode(inline.data).decode("ascii")
                                            await websocket.send_json(
                                                {"type": "audio", "data": audio_b64}
                                            )

                                if getattr(server_content, "turn_complete", False):
                                    await websocket.send_json({"type": "turn_complete"})

                            tool_call = getattr(response, "tool_call", None)
                            if tool_call and getattr(tool_call, "function_calls", None):
                                function_responses: list[types.FunctionResponse] = []
                                for fc in tool_call.function_calls:
                                    await websocket.send_json(
                                        {"type": "tool_start", "tool": fc.name}
                                    )
                                    db = SessionLocal()
                                    try:
                                        result, mutated = execute_voice_tool(
                                            db,
                                            user=user,
                                            tool_name=fc.name,
                                            args=dict(fc.args or {}),
                                            call_id=fc.id,
                                        )
                                    finally:
                                        db.close()

                                    await websocket.send_json(
                                        {
                                            "type": "tool_end",
                                            "tool": fc.name,
                                            "success": bool(result.get("success", False)),
                                        }
                                    )
                                    if mutated:
                                        await websocket.send_json(
                                            {"type": "mutation", "tool": fc.name}
                                        )

                                    function_responses.append(
                                        types.FunctionResponse(
                                            name=fc.name,
                                            id=fc.id,
                                            response=result,
                                        )
                                    )

                                await session.send_tool_response(
                                    function_responses=function_responses
                                )
                except asyncio.CancelledError:
                    pass
                except WebSocketDisconnect:
                    stop_event.set()
                except Exception as exc:
                    stop_event.set()
                    try:
                        await websocket.send_json({"type": "error", "message": str(exc)})
                    except Exception:
                        pass

            await asyncio.gather(browser_to_gemini(), gemini_to_browser())
    except Exception as exc:
        try:
            await websocket.send_json(
                {
                    "type": "error",
                    "message": f"Failed to connect to Gemini Live session: {exc}",
                }
            )
        except Exception:
            pass
