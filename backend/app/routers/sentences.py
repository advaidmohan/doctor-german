import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps.auth import get_current_user
from app.db.models import User
from app.models.schemas import SentenceListResponse, SentenceOut
from app.services import config_loader, plan_service, sentence_db

router = APIRouter(tags=["sentences"])
logger = logging.getLogger("doctorgerman.sentences")


@router.get("/api/sentences/list", response_model=SentenceListResponse)
async def list_sentences(
    lang: str | None = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SentenceListResponse:
    lang = lang or config_loader.get_default_language()
    sentences = sentence_db.list_for_user(db, lang, user)
    logger.info(
        "Listed %d sentences | lang=%s plan=%s",
        len(sentences),
        lang,
        user.plan.value,
    )
    return SentenceListResponse(sentences=sentences, total=len(sentences))


@router.get("/api/sentences", response_model=SentenceOut)
async def get_sentence(
    lang: str | None = Query(None),
    difficulty: str | None = Query(None),
    id: str | None = Query(None),
    index: int | None = Query(None, ge=0),
    after_id: str | None = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SentenceOut:
    lang = lang or config_loader.get_default_language()

    if id:
        chosen = sentence_db.get_for_user(db, id, lang, user)
    else:
        chosen = sentence_db.get_next_for_user(
            db,
            lang,
            user,
            difficulty=difficulty,
            after_id=after_id,
            index=index,
        )

    logger.info(
        "Sentence served | lang=%s difficulty=%s id=%s",
        lang,
        difficulty or "any",
        chosen.id,
    )
    return chosen
