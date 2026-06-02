import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from app.config.settings import settings

logger = logging.getLogger("doctorgerman.config")

_cache_mtime: float = 0
_app_config: dict[str, Any] | None = None
_voices: list[dict] | None = None
_sound_configs: dict[str, dict] = {}


def _read_json(path: Path) -> dict | list:
    if not path.exists():
        raise FileNotFoundError(path)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _config_path() -> Path:
    return settings.data_dir / "app.config.json"


def _voices_path() -> Path:
    return settings.data_dir / "voices.json"


def _sounds_path(lang: str) -> Path:
    return settings.data_dir / f"sounds.{lang}.json"


def reload_if_changed() -> None:
    global _cache_mtime, _app_config, _voices, _sound_configs
    path = _config_path()
    mtime = path.stat().st_mtime if path.exists() else 0
    if mtime != _cache_mtime:
        _app_config = None
        _voices = None
        _sound_configs = {}
        _cache_mtime = mtime
        logger.info("Config cache invalidated (file changed)")


def get_app_config() -> dict[str, Any]:
    global _app_config
    reload_if_changed()
    if _app_config is None:
        _app_config = _read_json(_config_path())  # type: ignore[assignment]
        logger.info("Loaded app.config.json")
    return _app_config


def get_voices() -> list[dict]:
    global _voices
    reload_if_changed()
    if _voices is None:
        data = _read_json(_voices_path())
        _voices = list(data.get("voices", []))
        preview_fallback = _default_preview_text()
        for v in _voices:
            if not v.get("preview_text"):
                v["preview_text"] = preview_fallback
        logger.info("Loaded %d voices from voices.json", len(_voices))
    return _voices


def get_voice_by_id(voice_id: str) -> dict | None:
    return next((v for v in get_voices() if v["id"] == voice_id), None)


def _default_preview_text() -> str:
    lang = get_app_config().get("default_language", "de")
    path = settings.data_dir / f"sentences.{lang}.json"
    if path.exists():
        data = _read_json(path)
        sentences = data.get("sentences", [])
        if sentences:
            return sentences[0].get("text", "")
    return ""


def get_sounds_config(lang: str) -> dict:
    reload_if_changed()
    if lang not in _sound_configs:
        path = _sounds_path(lang)
        if not path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"No sounds config for lang={lang}. Add sounds.{lang}.json",
            )
        _sound_configs[lang] = _read_json(path)  # type: ignore[assignment]
        logger.info("Loaded sounds.%s.json", lang)
    return _sound_configs[lang]


def get_difficulties() -> list[dict]:
    return list(get_app_config().get("difficulties", []))


def get_difficulty_ids() -> set[str]:
    return {d["id"] for d in get_difficulties()}


def get_default_language() -> str:
    return get_app_config().get("default_language", "de")


def get_language(lang: str) -> dict | None:
    return next(
        (l for l in get_app_config().get("languages", []) if l["code"] == lang),
        None,
    )


def get_scoring() -> dict:
    return get_app_config().get("scoring", {})


def get_thresholds() -> dict:
    return get_scoring().get("thresholds", {})


def get_weights() -> dict:
    return get_scoring().get("weights", {"text": 0.45, "pronunciation": 0.35, "audio": 0.2})


def get_limits() -> dict:
    return get_scoring().get("limits", {})


def get_recording_limits() -> dict:
    return get_app_config().get("recording", {})


def build_public_config() -> dict[str, Any]:
    """Config safe to expose to frontend."""
    cfg = get_app_config()
    return {
        "default_language": cfg.get("default_language"),
        "languages": cfg.get("languages", []),
        "difficulties": cfg.get("difficulties", []),
        "difficulty_badge_styles": cfg.get("difficulty_badge_styles", {}),
        "word_alignment_status": cfg.get("word_alignment_status", []),
        "feedback_categories": cfg.get("feedback_categories", []),
        "score_ring_colors": cfg.get("score_ring_colors", []),
        "recording": cfg.get("recording", {}),
        "scoring": {
            "thresholds": get_thresholds(),
        },
        "labels": {
            "ui": cfg.get("labels", {}).get("ui", {}),
        },
    }
