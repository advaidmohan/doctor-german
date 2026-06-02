import logging
import re
from statistics import mean

from faster_whisper import WhisperModel

from app.config.settings import settings
from app.services import config_loader

logger = logging.getLogger("doctorgerman.whisper")

_model: WhisperModel | None = None


def get_whisper_model() -> WhisperModel:
    global _model
    if _model is None:
        logger.info(
            "Loading Whisper model '%s' on %s…",
            settings.whisper_model,
            settings.whisper_device,
        )
        compute_type = (
            "int8" if settings.whisper_device == "cpu" else "float16"
        )
        _model = WhisperModel(
            settings.whisper_model,
            device=settings.whisper_device,
            compute_type=compute_type,
        )
        logger.info("Whisper model loaded")
    return _model


def is_whisper_loaded() -> bool:
    return _model is not None


def _whisper_cfg() -> dict:
    return config_loader.get_app_config().get("whisper", {})


def _language_context_prompt() -> str | None:
    """Generic language hint only — never includes the practice sentence."""
    if not settings.whisper_use_language_prompt:
        return None
    cfg = _whisper_cfg()
    hint = str(cfg.get("language_prompt", "")).strip()
    return hint or None


def _expected_sentence_prompt(expected_text: str) -> str | None:
    """Full sentence prompt — biases STT toward target text; off by default."""
    if not settings.whisper_use_expected_prompt or not expected_text:
        return None
    cfg = _whisper_cfg()
    prefix = str(cfg.get("prompt_prefix", "")).strip()
    text = re.sub(r"\s+", " ", expected_text.strip())
    max_chars = settings.whisper_prompt_max_chars
    if len(text) > max_chars:
        text = text[:max_chars].rsplit(" ", 1)[0]
    if prefix:
        return f"{prefix} {text}".strip()[:max_chars]
    return text[:max_chars]


def _clean_transcript(text: str) -> str:
    text = text.strip()
    text = re.sub(r"\s+", " ", text)
    for pattern in (
        r"^(untertitel|subtitles?|vielen dank f[uü]rs? zuschauen)\b.*$",
        r"^thank you for watching\.?$",
    ):
        if re.match(pattern, text.lower()):
            return ""
    return text


def _segments_to_text(segments) -> tuple[str, float]:
    seg_list = list(segments)
    if not seg_list:
        return "", -999.0
    text = " ".join(s.text.strip() for s in seg_list if s.text.strip()).strip()
    avg_logprob = mean(s.avg_logprob for s in seg_list)
    return _clean_transcript(text), avg_logprob


def _transcribe_once(
    model: WhisperModel,
    audio_path: str,
    whisper_lang: str,
    *,
    initial_prompt: str | None,
    beam_size: int | None = None,
) -> tuple[str, float]:
    cfg = _whisper_cfg()
    vad_params = cfg.get("vad_parameters") or {
        "min_silence_duration_ms": 400,
        "speech_pad_ms": 200,
    }
    beam = beam_size or settings.whisper_beam_size

    segments, info = model.transcribe(
        audio_path,
        language=whisper_lang,
        task="transcribe",
        beam_size=beam,
        best_of=settings.whisper_best_of,
        patience=1.0,
        length_penalty=1.0,
        repetition_penalty=1.05,
        no_repeat_ngram_size=2,
        temperature=settings.whisper_temperature_list,
        compression_ratio_threshold=2.2,
        log_prob_threshold=-1.0,
        no_speech_threshold=0.55,
        condition_on_previous_text=False,
        initial_prompt=initial_prompt,
        vad_filter=True,
        vad_parameters=vad_params,
        word_timestamps=False,
    )
    text, avg_lp = _segments_to_text(segments)
    logger.debug(
        "STT pass | prompt=%s | avg_logprob=%.3f | lang_prob=%.3f | text=%r",
        (initial_prompt or "")[:40],
        avg_lp,
        getattr(info, "language_probability", 0.0),
        text[:80],
    )
    return text, avg_lp


def transcribe(
    audio_path: str,
    language: str | None = None,
    expected_text: str | None = None,
) -> str:
    """Transcribe what the user actually said (unbiased STT by default)."""
    language = language or config_loader.get_default_language()
    lang_info = config_loader.get_language(language)
    whisper_lang = (lang_info or {}).get("whisper_code", language)

    logger.info(
        "Transcribing (literal STT) | file=%s lang=%s unbiased=%s",
        audio_path,
        whisper_lang,
        not settings.whisper_use_expected_prompt,
    )

    model = get_whisper_model()

    # 1) Primary: no sentence prompt — honest transcript
    text, avg_lp = _transcribe_once(model, audio_path, whisper_lang, initial_prompt=None)

    # 2) Optional: weak language-only hint if empty (still not the target sentence)
    lang_hint = _language_context_prompt()
    if not text and lang_hint:
        logger.info("Retry with language-only hint (no target sentence)")
        text, avg_lp = _transcribe_once(
            model, audio_path, whisper_lang, initial_prompt=lang_hint
        )

    # 3) Only if explicitly enabled: fall back to expected-sentence prompt
    exp_prompt = _expected_sentence_prompt(expected_text or "")
    if exp_prompt and (not text or avg_lp < settings.whisper_low_confidence_threshold):
        logger.warning(
            "Using expected-sentence Whisper prompt (may hide mispronunciation) — "
            "set DOCTOR_GERMAN_WHISPER_USE_EXPECTED_PROMPT=false for literal STT"
        )
        text2, avg_lp2 = _transcribe_once(
            model, audio_path, whisper_lang, initial_prompt=exp_prompt
        )
        if text2 and (not text or avg_lp2 > avg_lp):
            text, avg_lp = text2, avg_lp2

    # 4) High-beam retry without prompt
    if (
        settings.whisper_retry_high_beam
        and (not text or avg_lp < settings.whisper_low_confidence_threshold)
    ):
        logger.info("High-beam unbiased retry")
        text3, avg_lp3 = _transcribe_once(
            model,
            audio_path,
            whisper_lang,
            initial_prompt=None,
            beam_size=max(settings.whisper_beam_size, 8),
        )
        if text3 and avg_lp3 > avg_lp:
            text, avg_lp = text3, avg_lp3

    logger.info(
        "Literal transcript | avg_logprob=%.3f | text=%r",
        avg_lp,
        text[:120] + ("…" if len(text) > 120 else ""),
    )
    return text
