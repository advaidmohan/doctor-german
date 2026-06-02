import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Sentence, User, UserPlan, UserRole
from app.models.schemas import SentenceCreate, SentenceOut, SentenceUpdate
from app.services import config_loader


def _has_pro_access(user: User) -> bool:
    if user.role == UserRole.admin:
        return True
    return user.plan == UserPlan.pro


def _to_out(row: Sentence) -> SentenceOut:
    return SentenceOut(
        id=row.id,
        text=row.text,
        difficulty=row.difficulty,
        translation=row.translation,
        lang=row.lang,
        custom=row.is_custom,
        available_for_free=row.available_for_free,
    )


def list_active(db: Session, lang: str) -> list[SentenceOut]:
    rows = db.scalars(
        select(Sentence)
        .where(Sentence.lang == lang, Sentence.is_active.is_(True))
        .order_by(Sentence.sort_order.asc(), Sentence.id.asc())
    ).all()
    return [_to_out(r) for r in rows]


def list_for_user(db: Session, lang: str, user: User) -> list[SentenceOut]:
    rows = db.scalars(
        select(Sentence)
        .where(Sentence.lang == lang, Sentence.is_active.is_(True))
        .order_by(Sentence.sort_order.asc(), Sentence.id.asc())
    ).all()

    if _has_pro_access(user):
        return [_to_out(r) for r in rows if not r.is_custom]

    return [
        _to_out(r)
        for r in rows
        if not r.is_custom and r.available_for_free
    ]


def user_can_access_sentence(
    db: Session, user: User, sentence_id: str, lang: str | None = None
) -> bool:
    row = db.get(Sentence, sentence_id)
    if not row or not row.is_active:
        return False
    if lang and row.lang != lang:
        return False
    if row.is_custom:
        return False
    if _has_pro_access(user):
        return True
    return row.available_for_free


def list_all(db: Session, lang: str | None = None) -> list[SentenceOut]:
    q = select(Sentence).order_by(Sentence.lang.asc(), Sentence.sort_order.asc())
    if lang:
        q = q.where(Sentence.lang == lang)
    rows = db.scalars(q).all()
    return [_to_out(r) for r in rows]


def get_by_id(db: Session, sentence_id: str, lang: str | None = None) -> SentenceOut:
    row = db.get(Sentence, sentence_id)
    if not row or not row.is_active:
        raise HTTPException(status_code=404, detail="Sentence not found")
    if lang and row.lang != lang:
        raise HTTPException(status_code=404, detail="Sentence not found")
    return _to_out(row)


def get_for_user(
    db: Session, sentence_id: str, lang: str, user: User
) -> SentenceOut:
    out = get_by_id(db, sentence_id, lang)
    if not user_can_access_sentence(db, user, sentence_id, lang):
        if out.custom:
            raise HTTPException(
                status_code=403,
                detail="Custom sentences are available on the Pro plan only.",
            )
        raise HTTPException(
            status_code=403,
            detail="This sentence is not included in the free plan.",
        )
    return out


def get_next_for_user(
    db: Session,
    lang: str,
    user: User,
    *,
    difficulty: str | None = None,
    after_id: str | None = None,
    index: int | None = None,
) -> SentenceOut:
    sentences = list_for_user(db, lang, user)
    if difficulty:
        sentences = [s for s in sentences if s.difficulty == difficulty]
    if not sentences:
        raise HTTPException(status_code=404, detail="No sentences available")

    if index is not None:
        if index < 0 or index >= len(sentences):
            raise HTTPException(status_code=404, detail="Sentence index out of range")
        return sentences[index]

    if after_id:
        ids = [s.id for s in sentences]
        if after_id in ids:
            pos = ids.index(after_id)
            return sentences[(pos + 1) % len(sentences)]
        return sentences[0]

    return sentences[0]


def get_next(
    db: Session,
    lang: str,
    *,
    difficulty: str | None = None,
    after_id: str | None = None,
    index: int | None = None,
) -> SentenceOut:
    sentences = list_active(db, lang)
    if difficulty:
        sentences = [s for s in sentences if s.difficulty == difficulty]
    if not sentences:
        raise HTTPException(status_code=404, detail="No sentences available")

    if index is not None:
        if index < 0 or index >= len(sentences):
            raise HTTPException(status_code=404, detail="Sentence index out of range")
        return sentences[index]

    if after_id:
        ids = [s.id for s in sentences]
        if after_id in ids:
            pos = ids.index(after_id)
            return sentences[(pos + 1) % len(sentences)]
        return sentences[0]

    return sentences[0]


def create_sentence(db: Session, body: SentenceCreate) -> SentenceOut:
    lang = body.lang or config_loader.get_default_language()
    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Sentence text cannot be empty")

    valid = config_loader.get_difficulty_ids()
    diffs = config_loader.get_difficulties()
    default_diff = diffs[0]["id"] if diffs else "easy"
    difficulty = body.difficulty if body.difficulty in valid else default_diff

    dup = db.scalar(
        select(Sentence).where(
            Sentence.lang == lang,
            Sentence.text.ilike(text),
            Sentence.is_custom.is_(False),
        )
    )
    if dup:
        raise HTTPException(status_code=409, detail="This sentence already exists")

    max_order = db.scalar(
        select(Sentence.sort_order)
        .where(Sentence.lang == lang, Sentence.is_custom.is_(False))
        .order_by(Sentence.sort_order.desc())
        .limit(1)
    )
    sort_order = (max_order or 0) + 1
    sentence_id = f"de-{uuid.uuid4().hex[:8]}"

    row = Sentence(
        id=sentence_id,
        text=text,
        difficulty=difficulty,
        translation=body.translation.strip() if body.translation else None,
        lang=lang,
        sort_order=sort_order,
        is_active=True,
        available_for_free=body.available_for_free if body.available_for_free is not None else False,
        is_custom=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _to_out(row)


def create_custom_sentence(db: Session, user: User, body: SentenceCreate) -> SentenceOut:
    if not _has_pro_access(user):
        raise HTTPException(
            status_code=403,
            detail="Custom sentences require a Pro plan.",
        )

    lang = body.lang or config_loader.get_default_language()
    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Sentence text cannot be empty")

    valid = config_loader.get_difficulty_ids()
    diffs = config_loader.get_difficulties()
    default_diff = diffs[0]["id"] if diffs else "easy"
    difficulty = body.difficulty if body.difficulty in valid else default_diff

    max_order = db.scalar(
        select(Sentence.sort_order)
        .where(Sentence.created_by_user_id == user.id, Sentence.lang == lang)
        .order_by(Sentence.sort_order.desc())
        .limit(1)
    )
    sort_order = (max_order or 0) + 1
    sentence_id = f"custom-{uuid.uuid4().hex[:8]}"

    row = Sentence(
        id=sentence_id,
        text=text,
        difficulty=difficulty,
        translation=body.translation.strip() if body.translation else None,
        lang=lang,
        sort_order=sort_order,
        is_active=True,
        available_for_free=False,
        is_custom=True,
        created_by_user_id=user.id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _to_out(row)


def delete_custom_sentence(db: Session, user: User, sentence_id: str) -> None:
    row = db.get(Sentence, sentence_id)
    if not row or not row.is_custom:
        raise HTTPException(status_code=404, detail="Custom sentence not found")
    if row.created_by_user_id != user.id and user.role != UserRole.admin:
        raise HTTPException(status_code=403, detail="Not allowed to delete this sentence")
    db.delete(row)
    db.commit()


def update_sentence(db: Session, sentence_id: str, body: SentenceUpdate) -> SentenceOut:
    row = db.get(Sentence, sentence_id)
    if not row:
        raise HTTPException(status_code=404, detail="Sentence not found")

    if body.text is not None:
        text = body.text.strip()
        if not text:
            raise HTTPException(status_code=400, detail="Sentence text cannot be empty")
        row.text = text
    if body.difficulty is not None:
        valid = config_loader.get_difficulty_ids()
        if body.difficulty not in valid:
            raise HTTPException(status_code=400, detail="Invalid difficulty")
        row.difficulty = body.difficulty
    if body.translation is not None:
        row.translation = body.translation.strip() or None
    if body.lang is not None:
        row.lang = body.lang
    if body.sort_order is not None:
        row.sort_order = body.sort_order
    if body.is_active is not None:
        row.is_active = body.is_active
    if body.available_for_free is not None and not row.is_custom:
        row.available_for_free = body.available_for_free

    db.commit()
    db.refresh(row)
    return _to_out(row)


def delete_sentence(db: Session, sentence_id: str) -> None:
    row = db.get(Sentence, sentence_id)
    if not row:
        raise HTTPException(status_code=404, detail="Sentence not found")
    db.delete(row)
    db.commit()
