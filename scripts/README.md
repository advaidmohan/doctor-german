# Scripts (local development only)

These scripts are **shortcuts for running the app on your machine**. They are not required in production.

| Script | Purpose |
|--------|---------|
| `run-be.sh` | Starts the Python API (reads `backend/.env`) |
| `run-fe.sh` | Starts the Next.js UI (reads `frontend/.env.local`) |

## Production

On a server you typically use your process manager or Docker instead of these scripts. Only change URLs in:

- `backend/.env` — `DOCTOR_GERMAN_FRONTEND_URL`, `DOCTOR_GERMAN_PUBLIC_API_URL`, `DOCTOR_GERMAN_CORS_ORIGINS`
- `frontend/.env.local` or build-time env — `NEXT_PUBLIC_API_URL`

No code changes needed when moving from dev to prod.
