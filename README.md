# Doctor German — Pronunciation Practice App

Practice German pronunciation with neural text-to-speech, voice recording, and free local analysis.

## 100% free stack (no paid cloud AI)

This project does **not** use OpenAI, Claude, Anthropic, or any paid API keys.

| Component | What it uses |
|-----------|----------------|
| Speech-to-text | **faster-whisper** — open model runs on your machine |
| Text-to-speech | **edge-tts** — free Microsoft Edge voices (no key) |
| Coaching / feedback | **Rule engine** + JSON config (no LLM API) |
| Scoring | jiwer, phonemizer, librosa — all local |

> “Whisper” is an open-source model name. We run it **locally** via `faster-whisper`, not the OpenAI cloud API.

## Stack

| Folder | Tech |
|--------|------|
| [`frontend/`](frontend/) | Next.js, React Three Fiber, Framer Motion |
| [`backend/`](backend/) | FastAPI, edge-tts, faster-whisper, jiwer, phonemizer, librosa |

## Prerequisites

- **Node.js 20+**
- **Python 3.11+**
- **ffmpeg** — `brew install ffmpeg` (macOS)
- **espeak-ng** (optional, for phoneme hints) — `brew install espeak-ng`
- **PostgreSQL** — local instance (e.g. port `15432`). The app does **not** start Postgres for you.

On first analyze, **faster-whisper** downloads the configured model (default **`small`**, ~500 MB). Use `medium` for best German accuracy if your machine is fast enough.

### Database (your existing local Postgres)

In `backend/.env`, set your real connection string:

```env
DOCTOR_GERMAN_DATABASE_URL=postgresql+psycopg2://YOUR_USER:YOUR_PASSWORD@localhost:15432/YOUR_DATABASE
```

Create the database if needed (in `psql`):

```sql
CREATE DATABASE your_database_name;
```

On backend start, Doctor German will:

- Create `users` and `sentences` tables if missing
- Seed **5 default German sentences** if the table is empty
- Create the **admin** user if none exists (`DOCTOR_GERMAN_ADMIN_EMAIL` / `DOCTOR_GERMAN_ADMIN_PASSWORD`)

Install new Python deps after pull:

```bash
cd backend && source .venv/bin/activate && pip install -r requirements.txt
```

## Quick start (local)

The [`scripts/`](scripts/) folder is only for **easy local testing**. Production uses the same app with different URLs in `.env` files.

1. Copy env files:
   ```bash
   cp backend/.env.example backend/.env
   cp frontend/.env.local.example frontend/.env.local
   ```
2. Run (two terminals):
   ```bash
   ./scripts/run-be.sh
   ./scripts/run-fe.sh
   ```
3. Open **http://localhost:3000** → sign in at **/login** → **/practice** (sequential sentences from DB) or **/admin/sentences** (admin only).

Pass `--install` to force reinstall dependencies: `./scripts/run-be.sh --install`

### Pages

| Route | Purpose |
|-------|---------|
| `/` | Home — overview (3D showcase) |
| `/login` | Sign in / register (`user` role) |
| `/practice` | Practice — sentences from DB in order (login required) |
| `/admin/sentences` | Admin — add/edit/delete sentences (`admin` role) |

## Production (only change `.env`)

See [`.env.production.example`](.env.production.example). Example:

**`backend/.env`**
```env
DOCTOR_GERMAN_FRONTEND_URL=https://app.yourdomain.com
DOCTOR_GERMAN_PUBLIC_API_URL=https://api.yourdomain.com
DOCTOR_GERMAN_CORS_ORIGINS=https://app.yourdomain.com
```

**`frontend/.env.local`** (or host env before `npm run build`)
```env
NEXT_PUBLIC_API_URL=https://api.yourdomain.com
```

No code changes. No hardcoded localhost in application logic — URLs come from env only.

### Manual start

**Backend**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend**

```bash
cd frontend
cp .env.local.example .env.local   # optional
npm install
npm run dev
```

Open **http://localhost:3000**

## User flow

1. **Start practice** — pick difficulty and a voice (5 German neural voices), or switch to **My sentences** to add your own German text
2. **Hear reference** — edge-tts generates the sentence (Piper fallback if offline)
3. **Record** — speak the sentence (max 30 seconds)
4. **Results** — overall accuracy %, word/pronunciation/rhythm breakdown, tips, playback

Custom sentences are saved in [`backend/data/sentences.custom.de.json`](backend/data/sentences.custom.de.json) and included in random practice pools.

## Configuration (no hardcoded logic)

All behavior is driven by JSON under [`backend/data/`](backend/data/) — edit these files to change the app without touching code:

| File | Purpose |
|------|---------|
| [`app.config.json`](backend/app.config.json) | Languages, difficulties, scoring weights, UI styles, feedback/tip **rules**, label templates |
| [`voices.json`](backend/data/voices.json) | TTS voices |
| [`sounds.de.json`](backend/data/sounds.de.json) | Pronunciation sound patterns + phoneme hint rules (per language) |
| [`sentences.de.json`](backend/data/sentences.de.json) | Built-in practice sentences |
| [`sentences.custom.de.json`](backend/data/sentences.custom.de.json) | User-added sentences (runtime) |

Frontend loads settings from **`GET /api/config`** on startup (difficulties, colors, alignment styles, recording limits).

Feedback and tips are generated by **rule engine** + templates in `app.config.json` using your actual scores, alignment, and errors — not fixed strings in code.

## Environment variables

**Backend** — copy [`backend/.env.example`](backend/.env.example) to `backend/.env`:

| Variable | Default | Description |
|----------|---------|-------------|
| `DOCTOR_GERMAN_HOST` | `0.0.0.0` | Bind address |
| `DOCTOR_GERMAN_PORT` | `8000` | API port |
| `DOCTOR_GERMAN_FRONTEND_URL` | — | Your UI URL (used for CORS if `CORS_ORIGINS` empty) |
| `DOCTOR_GERMAN_PUBLIC_API_URL` | — | Public API URL (documentation / future absolute links) |
| `DOCTOR_GERMAN_LOG_LEVEL` | `INFO` | `DEBUG` for verbose request logs |
| `DOCTOR_GERMAN_CORS_ORIGINS` | — | Comma-separated allowed origins (required in prod) |
| `DOCTOR_GERMAN_WHISPER_MODEL` | `small` | `tiny`/`base`/`small`/`medium` — larger = better German STT |
| `DOCTOR_GERMAN_WHISPER_DEVICE` | `cpu` | `cpu` or `cuda` |
| `DOCTOR_GERMAN_WHISPER_USE_EXPECTED_PROMPT` | `false` | `true` biases STT toward the target sentence (hides mistakes) |
| `DOCTOR_GERMAN_AUDIO_ENHANCE_FOR_STT` | `true` | ffmpeg level/normalize before Whisper |
| `DOCTOR_GERMAN_PRELOAD_WHISPER` | `true` | Load model on startup (avoids first-request freeze) |

**Frontend** — copy [`frontend/.env.local.example`](frontend/.env.local.example) to `frontend/.env.local`:

| Variable | Default | Description |
|----------|---------|-------------|
| `NEXT_PUBLIC_API_URL` | **required** | Backend URL (no default in code) |
| `NEXT_PUBLIC_ANALYZE_TIMEOUT_MS` | `300000` | Max wait for analysis (ms) |

Backend logs every request as `→ GET /api/...` and `← ... status=200`.

## Piper offline fallback (optional)

If edge-tts is unavailable, install [Piper](https://github.com/rhasspy/piper) and place a German model at:

`backend/models/piper/de_DE-thorsten-medium.onnx`

## API endpoints

- `GET /api/health`
- `GET /api/voices`
- `GET /api/sentences?lang=de&difficulty=easy`
- `POST /api/tts` — `{ "text", "voice_id" }`
- `POST /api/analyze` — multipart: `audio`, `expected_text`, `voice_id`, `lang`

## License

MIT — uses free/open-source libraries only.
