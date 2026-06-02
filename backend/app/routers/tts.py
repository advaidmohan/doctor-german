import logging

from fastapi import APIRouter, Depends, HTTPException

from app.db.models import User
from app.deps.auth import get_current_user
from app.models.schemas import TtsRequest, TtsResponse, VoiceOut
from app.services import plan_service
from app.services import user_cache_service
from app.services.tts_service import synthesize

router = APIRouter(tags=["tts"])
logger = logging.getLogger("doctorgerman.tts")


@router.get("/api/voices", response_model=list[VoiceOut])
async def list_voices(user: User = Depends(get_current_user)) -> list[VoiceOut]:
    return plan_service.filter_voices_for_user(user)


@router.post("/api/tts", response_model=TtsResponse)
async def create_tts(
    body: TtsRequest,
    user: User = Depends(get_current_user),
) -> TtsResponse:
    plan_service.assert_voice_allowed(user, body.voice_id)
    logger.info("TTS request | voice=%s text_len=%d", body.voice_id, len(body.text))
    try:
        result = await synthesize(body.text, body.voice_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e

    tts_key = user_cache_service.reference_key(body.text, body.voice_id)
    user_path = user_cache_service.copy_for_user(
        user.id, result.path, "tts", tts_key
    )
    logger.info(
        "TTS complete | user_file=%s offline=%s", user_path.name, result.offline_mode
    )
    return TtsResponse(
        audio_url=f"/cache/{user_path.name}",
        offline_mode=result.offline_mode,
    )
