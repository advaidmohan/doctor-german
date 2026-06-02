import asyncio
import logging
import shutil
import time
from collections import defaultdict

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile

from app.config.settings import settings
from app.config.voices import VOICE_BY_ID
from app.db.models import User
from app.deps.auth import get_current_user
from app.services import config_loader, plan_service
from app.models.schemas import AnalyzeResponse
from app.services import scoring_service, whisper_service
from app.services.audio_utils import normalize_upload
from app.services import user_cache_service
from app.services.tts_service import synthesize

router = APIRouter(tags=["analyze"])
logger = logging.getLogger("doctorgerman.analyze")

_rate_buckets: dict[str, list[float]] = defaultdict(list)


def _check_rate_limit(client: str) -> None:
    now = time.time()
    window = _rate_buckets[client]
    _rate_buckets[client] = [t for t in window if now - t < 60]
    if len(_rate_buckets[client]) >= settings.rate_limit_per_minute:
        raise HTTPException(status_code=429, detail="Too many requests. Try again shortly.")
    _rate_buckets[client].append(now)


@router.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze(
    request: Request,
    audio: UploadFile = File(...),
    expected_text: str = Form(...),
    voice_id: str = Form(...),
    lang: str | None = Form(None),
    user: User = Depends(get_current_user),
) -> AnalyzeResponse:
    lang = lang or config_loader.get_default_language()
    client = request.client.host if request.client else "unknown"
    _check_rate_limit(client)
    plan_service.assert_voice_allowed(user, voice_id)

    logger.info(
        "Analyze request | client=%s voice=%s lang=%s text_len=%d filename=%s",
        client,
        voice_id,
        lang,
        len(expected_text),
        audio.filename,
    )

    if voice_id not in VOICE_BY_ID:
        raise HTTPException(status_code=400, detail="Invalid voice_id")

    suffix = ".webm"
    if audio.filename and "." in audio.filename:
        suffix = "." + audio.filename.rsplit(".", 1)[-1].lower()

    raw = await audio.read()
    logger.info("Received audio upload: %d bytes", len(raw))

    if len(raw) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="File too large (max 5 MB)")

    user_norm = await asyncio.to_thread(
        normalize_upload, raw, suffix, settings.cache_dir, user.id
    )
    rec_key = user_cache_service.recording_key(expected_text, str(time.time()))
    user_wav = user_cache_service.user_cache_path(user.id, "rec", rec_key)
    await asyncio.to_thread(shutil.copy, user_norm, user_wav)
    user_norm.unlink(missing_ok=True)
    logger.info("Normalized user audio → %s", user_wav.name)

    try:
        tts_result = await synthesize(expected_text, voice_id)
        ref_path = tts_result.path
        logger.info("Reference TTS ready | offline=%s file=%s", tts_result.offline_mode, ref_path.name)
    except RuntimeError as e:
        logger.error("TTS failed: %s", e)
        raise HTTPException(status_code=503, detail=str(e)) from e

    try:
        transcript = await asyncio.to_thread(
            whisper_service.transcribe,
            str(user_wav),
            lang,
            expected_text,
        )
    except Exception as e:
        logger.exception("Transcription failed")
        raise HTTPException(status_code=500, detail=f"Transcription failed: {e}") from e

    ref_key = user_cache_service.reference_key(expected_text, voice_id)
    ref_user = await asyncio.to_thread(
        user_cache_service.copy_for_user, user.id, ref_path, "ref", ref_key
    )
    ref_url = f"/cache/{ref_user.name}"
    user_url = f"/cache/{user_wav.name}"

    try:
        result = await asyncio.to_thread(
            scoring_service.analyze_recording,
            expected_text,
            str(user_wav),
            str(ref_path),
            transcript,
            lang,
            ref_url,
            user_url,
        )
        result.offline_mode = tts_result.offline_mode
        logger.info(
            "Analyze complete | overall=%d text=%d pron=%d audio=%d",
            result.overall_accuracy,
            result.text_accuracy,
            result.pronunciation_score,
            result.audio_similarity,
        )
        return result
    except ValueError as e:
        logger.warning("Analyze validation failed: %s", e)
        raise HTTPException(status_code=422, detail=str(e)) from e
