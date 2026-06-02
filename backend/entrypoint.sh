#!/bin/sh
set -eu

echo "Doctor German backend — bootstrap"
python -m app.docker_entry

HOST="${DOCTOR_GERMAN_HOST:-0.0.0.0}"
PORT="${DOCTOR_GERMAN_PORT:-8000}"
LOG_LEVEL="${DOCTOR_GERMAN_LOG_LEVEL:-INFO}"
UVICORN_LOG_LEVEL="$(echo "$LOG_LEVEL" | tr '[:upper:]' '[:lower:]')"

RELOAD_FLAG=""
if [ "${DOCTOR_GERMAN_RELOAD:-false}" = "true" ]; then
  RELOAD_FLAG="--reload"
fi

echo "Doctor German backend — starting uvicorn on ${HOST}:${PORT}"
exec uvicorn app.main:app \
  ${RELOAD_FLAG} \
  --host "$HOST" \
  --port "$PORT" \
  --log-level "$UVICORN_LOG_LEVEL"
