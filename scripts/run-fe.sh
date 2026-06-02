#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FRONTEND="$ROOT/frontend"
PORT="${DOCTOR_GERMAN_FE_PORT:-3000}"

cd "$FRONTEND"

if [[ ! -f .env.local ]] && [[ -f .env.local.example ]]; then
  cp .env.local.example .env.local
  echo "Created frontend/.env.local from .env.local.example"
fi

if [[ "${1:-}" == "--install" ]] || [[ ! -d node_modules ]]; then
  echo "Installing frontend dependencies…"
  npm install
fi

API_URL="${NEXT_PUBLIC_API_URL:-<set in frontend/.env.local>}"
echo "Starting Doctor German frontend (port ${PORT})"
echo "  API URL: ${API_URL}"
exec npm run dev -- --port "$PORT"
