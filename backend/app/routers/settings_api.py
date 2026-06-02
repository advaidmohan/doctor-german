import logging

from fastapi import APIRouter, Query

from app.services import config_loader

router = APIRouter(tags=["config"])
logger = logging.getLogger("doctorgerman.config")


@router.get("/api/config")
async def get_config(lang: str | None = Query(None)) -> dict:
    lang = lang or config_loader.get_default_language()
    public = config_loader.build_public_config()
    try:
        public["sounds"] = config_loader.get_sounds_config(lang).get("sounds", [])
    except Exception:
        public["sounds"] = []
    logger.info("Served app config | lang=%s", lang)
    return public
