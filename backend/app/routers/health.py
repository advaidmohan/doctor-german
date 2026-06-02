from fastapi import APIRouter
from sqlalchemy import text

from app.config.settings import settings
from app.db.session import engine
from app.models.schemas import HealthResponse
from app.services import whisper_service

router = APIRouter(tags=["health"])

# No OpenAI / Claude / paid cloud APIs — local Whisper + free edge-tts only
FREE_STACK_SERVICES = [
    "faster-whisper (local STT)",
    "edge-tts (free neural TTS)",
    "phonemizer + espeak-ng",
    "rule-based coaching (no LLM API)",
]


def _database_ok() -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


@router.get("/api/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    db_ok = _database_ok()
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        whisper_loaded=whisper_service.is_whisper_loaded(),
        whisper_model=settings.whisper_model,
        database_ok=db_ok,
        stack="free-local",
        services=FREE_STACK_SERVICES,
    )
