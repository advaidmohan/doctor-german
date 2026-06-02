import asyncio
import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path

import edge_tts

from app.config.settings import settings
from app.config.voices import VOICE_BY_ID, Voice


class TtsResult:
    def __init__(self, path: Path, offline_mode: bool):
        self.path = path
        self.offline_mode = offline_mode


async def generate_edge_tts(text: str, voice: Voice, out_path: Path) -> None:
    communicate = edge_tts.Communicate(text, voice.edge_voice)
    await communicate.save(str(out_path))


def generate_piper_tts(text: str, out_path: Path) -> bool:
    piper = shutil.which(settings.piper_binary)
    if not piper or not settings.piper_model_path.exists():
        return False

    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write(text)
        text_path = f.name

    try:
        cmd = [
            piper,
            "--model",
            str(settings.piper_model_path),
            "--output_file",
            str(out_path),
            "--file",
            text_path,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        return result.returncode == 0 and out_path.exists()
    finally:
        Path(text_path).unlink(missing_ok=True)


async def synthesize(text: str, voice_id: str) -> TtsResult:
    voice = VOICE_BY_ID.get(voice_id)
    if not voice:
        raise ValueError(f"Unknown voice: {voice_id}")

    key = hashlib.sha256(f"{voice_id}:{text}".encode()).hexdigest()[:16]
    wav_path = settings.cache_dir / f"tts_{key}.wav"
    mp3_path = settings.cache_dir / f"tts_{key}.mp3"

    if wav_path.exists():
        return TtsResult(wav_path, offline_mode=False)

    offline_mode = False

    try:
        await generate_edge_tts(text, voice, mp3_path)
        from app.services.audio_utils import convert_to_wav

        convert_to_wav(mp3_path, wav_path)
        mp3_path.unlink(missing_ok=True)
        return TtsResult(wav_path, offline_mode=False)
    except Exception:
        offline_mode = True
        if generate_piper_tts(text, wav_path):
            return TtsResult(wav_path, offline_mode=True)
        raise RuntimeError(
            "TTS failed. Check internet for edge-tts or install Piper with a German model."
        )
