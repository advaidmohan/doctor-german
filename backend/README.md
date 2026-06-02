# Doctor German Backend

FastAPI service for TTS, speech-to-text, and pronunciation scoring.

## Run

From project root:

```bash
./scripts/run-be.sh
```

Or manually:

```bash
cp .env.example .env   # edit DOCTOR_GERMAN_* as needed
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Every request is logged, e.g. `→ GET /api/sentences?lang=de` and `← ... status=200`.
Set `DOCTOR_GERMAN_LOG_LEVEL=DEBUG` in `.env` for more detail.

## Dependencies

- **edge-tts** — online neural TTS (no API key)
- **faster-whisper** — local STT
- **jiwer** — word error rate
- **phonemizer** + **espeak-ng** — phoneme comparison
- **librosa** — MFCC + DTW audio similarity
- **ffmpeg** — audio normalization (system install)

## Piper fallback

Download a German Piper voice and place it at `models/piper/de_DE-thorsten-medium.onnx`. Ensure `piper` is on your PATH.

## Docker

Build and run (PostgreSQL must be reachable; all `DOCTOR_GERMAN_*` vars required):

```bash
cd backend
docker build -t doctorgerman-backend .
docker run --rm -p 8000:8000 --env-file .env doctorgerman-backend
```

On container start, `entrypoint.sh` runs `app.docker_entry`, which:

1. Waits for PostgreSQL (`DOCTOR_GERMAN_DB_WAIT_ATTEMPTS` / `DOCTOR_GERMAN_DB_WAIT_SLEEP`)
2. Creates the app database if missing, tables, schema migrations, default sentences, and admin user (`init_database`)
3. Starts uvicorn

The same bootstrap also runs on API startup via FastAPI lifespan (idempotent).
