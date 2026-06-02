"""Free vs Pro access limits for voices and sentences."""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config.voices import get_voices
from app.db.models import User, UserPlan, UserRole
from app.models.schemas import SentenceOut, VoiceOut
from app.services import sentence_db

FREE_VOICE_COUNT = 2


def has_pro_access(user: User) -> bool:
    if user.role == UserRole.admin:
        return True
    return user.plan == UserPlan.pro


def allowed_voice_ids(user: User) -> set[str]:
    if has_pro_access(user):
        return {v.id for v in get_voices()}
    voices = get_voices()
    return {v.id for v in voices[:FREE_VOICE_COUNT]}


def assert_voice_allowed(user: User, voice_id: str) -> None:
    if voice_id not in allowed_voice_ids(user):
        raise HTTPException(
            status_code=403,
            detail="This voice is available on the Pro plan. Upgrade to access all voices.",
        )


def filter_voices_for_user(user: User) -> list[VoiceOut]:
    allowed = allowed_voice_ids(user)
    return [
        VoiceOut(
            id=v.id,
            name=v.name,
            gender=v.gender,
            locale=v.locale,
            color=v.color,
            preview_text=v.preview_text,
        )
        for v in get_voices()
        if v.id in allowed
    ]


def list_sentences_for_user(db: Session, lang: str, user: User) -> list[SentenceOut]:
    return sentence_db.list_for_user(db, lang, user)


def filter_sentences_for_user(
    user: User, sentences: list[SentenceOut]
) -> list[SentenceOut]:
    """Legacy helper when a pre-fetched list is already scoped."""
    return sentences


def assert_sentence_allowed(db: Session, user: User, sentence: SentenceOut) -> None:
    if sentence_db.user_can_access_sentence(db, user, sentence.id, sentence.lang):
        return
    if sentence.custom:
        raise HTTPException(
            status_code=403,
            detail="Custom sentences are available on the Pro plan only.",
        )
    raise HTTPException(
        status_code=403,
        detail="This sentence is not included in the free plan. Upgrade to Pro for full access.",
    )
