"""Per-user audio cache files under cache_dir — purged on logout."""

import logging
import shutil
from pathlib import Path

from app.config.settings import settings
from app.services.audio_utils import cache_key

logger = logging.getLogger("doctorgerman.cache")

# Filename pattern: {user_id}_{kind}_{hash}.wav
_KINDS = ("rec", "ref", "tts", "norm")


def user_cache_path(user_id: str, kind: str, key: str) -> Path:
    if kind not in _KINDS:
        raise ValueError(f"Unknown cache kind: {kind}")
    safe_id = user_id.replace("/", "").replace("..", "")
    return settings.cache_dir / f"{safe_id}_{kind}_{key}.wav"


def copy_for_user(user_id: str, source: Path, kind: str, key: str) -> Path:
    """Copy shared/generated audio into this user's cache namespace."""
    dest = user_cache_path(user_id, kind, key)
    if not dest.exists() or dest.stat().st_size == 0:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, dest)
    return dest


def purge_user_cache(user_id: str) -> int:
    """Delete all cache files owned by user_id. Returns number of files removed."""
    safe_id = user_id.replace("/", "").replace("..", "")
    prefix = f"{safe_id}_"
    removed = 0
    cache_dir = settings.cache_dir
    if not cache_dir.is_dir():
        return 0

    for path in cache_dir.iterdir():
        if not path.is_file():
            continue
        name = path.name
        if not name.startswith(prefix):
            continue
        # Only remove known user-owned patterns
        rest = name[len(prefix) :]
        if not any(rest.startswith(f"{k}_") for k in _KINDS):
            continue
        try:
            path.unlink(missing_ok=True)
            removed += 1
        except OSError as e:
            logger.warning("Could not delete cache file %s: %s", path.name, e)

    if removed:
        logger.info("Purged %d cache file(s) for user_id=%s", removed, safe_id)
    return removed


def recording_key(expected_text: str, timestamp: str) -> str:
    return cache_key(expected_text, timestamp)


def reference_key(expected_text: str, voice_id: str) -> str:
    return cache_key(expected_text, voice_id)
