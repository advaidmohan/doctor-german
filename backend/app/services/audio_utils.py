import hashlib
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from fastapi import HTTPException

from app.config.settings import settings


def cache_key(*parts: str) -> str:
    raw = "|".join(parts).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def convert_to_wav(
    input_path: Path,
    output_path: Path,
    sample_rate: int = 16000,
    *,
    enhance: bool | None = None,
) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise HTTPException(
            status_code=500,
            detail="ffmpeg is required. Install with: brew install ffmpeg",
        )

    use_enhance = settings.audio_enhance_for_stt if enhance is None else enhance
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(input_path),
    ]
    if use_enhance:
        # Normalize level + keep speech band for clearer Whisper input
        cmd.extend(
            [
                "-af",
                "highpass=f=80,lowpass=f=12000,dynaudnorm=f=75:g=15",
            ]
        )
    cmd.extend(
        [
            "-ar",
            str(sample_rate),
            "-ac",
            "1",
            "-f",
            "wav",
            str(output_path),
        ]
    )
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise HTTPException(
            status_code=400,
            detail=f"Audio conversion failed: {result.stderr[-500:]}",
        )


def normalize_upload(
    upload_bytes: bytes,
    suffix: str,
    cache_dir: Path,
    user_id: str | None = None,
) -> Path:
    if len(upload_bytes) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large (max 5 MB)")

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(upload_bytes)
        tmp_path = Path(tmp.name)

    norm_hash = cache_key(suffix, str(len(upload_bytes)), str(time.time_ns()))
    if user_id:
        safe_id = user_id.replace("/", "").replace("..", "")
        out_path = cache_dir / f"{safe_id}_norm_{norm_hash}.wav"
    else:
        out_path = cache_dir / f"norm_{norm_hash}.wav"
    convert_to_wav(tmp_path, out_path)
    tmp_path.unlink(missing_ok=True)
    return out_path
