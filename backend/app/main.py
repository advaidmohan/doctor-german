import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config.settings import settings
from app.logging_config import setup_logging
from app.middleware.request_logging import RequestLoggingMiddleware
from app.db.init_db import init_database
from app.routers import admin, analyze, auth, health, sentences, settings_api, tts
from app.services import whisper_service

setup_logging()
logger = logging.getLogger("doctorgerman")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.cache_dir.mkdir(parents=True, exist_ok=True)
    logger.info("Doctor German backend starting")
    await asyncio.to_thread(init_database)
    logger.info("  host=%s port=%s", settings.host, settings.port)
    logger.info("  cors_origins=%s allow_all=%s", settings.cors_origins, settings.cors_allow_all)
    logger.info("  whisper_model=%s device=%s preload=%s", settings.whisper_model, settings.whisper_device, settings.preload_whisper)
    logger.info("  cache_dir=%s", settings.cache_dir)

    if settings.preload_whisper:
        logger.info("Preloading Whisper model (first run may download weights)…")
        await asyncio.to_thread(whisper_service.get_whisper_model)
        logger.info("Whisper model ready")

    yield
    logger.info("Doctor German backend shutdown")


api = FastAPI(
    title="Doctor German API",
    description="Free pronunciation practice backend",
    version="1.0.0",
    lifespan=lifespan,
)

api.add_middleware(RequestLoggingMiddleware)

if settings.cors_allow_all:
    api.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
else:
    api.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

api.mount("/cache", StaticFiles(directory=str(settings.cache_dir)), name="cache")

api.include_router(settings_api.router)
api.include_router(health.router)
api.include_router(auth.router)
api.include_router(admin.router)
api.include_router(sentences.router)
api.include_router(tts.router)
api.include_router(analyze.router)

# If deployed behind a reverse proxy under a base path (e.g. /drgerman),
# mount the entire API (including /api/* and /cache/*) under that prefix.
app = api if not settings.base_path else FastAPI()
if settings.base_path:
    app.mount(settings.base_path, api)
