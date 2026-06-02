#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND="$ROOT/backend"
VENV="$BACKEND/.venv"
ENV_FILE="$BACKEND/.env"

cd "$BACKEND"

# Load backend/.env (all DOCTOR_GERMAN_* variables — no defaults in code)
if [[ ! -f "$ENV_FILE" ]]; then
  echo "Missing backend/.env — copy backend/.env.example to backend/.env and edit."
  exit 1
fi
set -a
# shellcheck source=/dev/null
source "$ENV_FILE"
set +a
echo "Loaded config from backend/.env"

: "${DOCTOR_GERMAN_HOST:?Set DOCTOR_GERMAN_HOST in backend/.env}"
: "${DOCTOR_GERMAN_PORT:?Set DOCTOR_GERMAN_PORT in backend/.env}"
: "${DOCTOR_GERMAN_RELOAD:?Set DOCTOR_GERMAN_RELOAD in backend/.env}"
: "${DOCTOR_GERMAN_LOG_LEVEL:?Set DOCTOR_GERMAN_LOG_LEVEL in backend/.env}"

HOST="$DOCTOR_GERMAN_HOST"
PORT="$DOCTOR_GERMAN_PORT"
RELOAD="$DOCTOR_GERMAN_RELOAD"
LOG_LEVEL="$DOCTOR_GERMAN_LOG_LEVEL"

export DOCTOR_GERMAN_LOG_LEVEL="$LOG_LEVEL"

if [[ ! -d "$VENV" ]]; then
  echo "Creating Python virtual environment…"
  python3 -m venv "$VENV"
fi

# shellcheck source=/dev/null
source "$VENV/bin/activate"

if [[ "${1:-}" == "--install" ]] || ! python -c "import fastapi" 2>/dev/null; then
  echo "Installing backend dependencies…"
  pip install -r requirements.txt
fi

RELOAD_FLAG=""
if [[ "$RELOAD" == "true" ]]; then
  RELOAD_FLAG="--reload"
fi

echo "Starting Doctor German backend (port ${PORT})"
echo "  Public API URL: ${DOCTOR_GERMAN_PUBLIC_API_URL}"
echo "  Frontend URL:   ${DOCTOR_GERMAN_FRONTEND_URL}"
echo "  CORS origins:   ${DOCTOR_GERMAN_CORS_ORIGINS}"
echo "  Log level:      ${LOG_LEVEL}"
echo "  Whisper:        ${DOCTOR_GERMAN_WHISPER_MODEL} (preload=${DOCTOR_GERMAN_PRELOAD_WHISPER})"

UVICORN_LOG_LEVEL="$(echo "$LOG_LEVEL" | tr '[:upper:]' '[:lower:]')"
exec uvicorn app.main:app $RELOAD_FLAG --host "$HOST" --port "$PORT" --log-level "$UVICORN_LOG_LEVEL"
