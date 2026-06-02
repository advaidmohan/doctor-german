import json
import logging
import uuid
from pathlib import Path

from fastapi import HTTPException

from app.config.settings import settings
from app.models.schemas import SentenceCreate, SentenceOut
from app.services import config_loader

logger = logging.getLogger("doctorgerman.sentences")


def _load_json_sentences(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return list(data.get("sentences", []))


def _save_custom(lang: str, sentences: list[dict]) -> None:
    path = _custom_path(lang)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"lang": lang, "sentences": sentences}, f, ensure_ascii=False, indent=2)
    logger.info("Saved %d custom sentences to %s", len(sentences), path.name)


def _builtin_path(lang: str) -> Path:
    return settings.data_dir / f"sentences.{lang}.json"


def _custom_path(lang: str) -> Path:
    return settings.data_dir / f"sentences.custom.{lang}.json"


def _default_difficulty() -> str:
    diffs = config_loader.get_difficulties()
    return diffs[0]["id"] if diffs else "easy"


def load_builtin(lang: str) -> list[dict]:
    path = _builtin_path(lang)
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"No sentences for lang={lang}")
    return _load_json_sentences(path)


def load_custom(lang: str) -> list[dict]:
    return _load_json_sentences(_custom_path(lang))


def load_all(lang: str) -> list[SentenceOut]:
    builtin = load_builtin(lang)
    custom = load_custom(lang)
    default_diff = _default_difficulty()
    result: list[SentenceOut] = []
    for s in builtin:
        result.append(
            SentenceOut(
                id=s["id"],
                text=s["text"],
                difficulty=s.get("difficulty", default_diff),
                translation=s.get("translation"),
                lang=lang,
                custom=False,
            )
        )
    for s in custom:
        result.append(
            SentenceOut(
                id=s["id"],
                text=s["text"],
                difficulty=s.get("difficulty", default_diff),
                translation=s.get("translation"),
                lang=lang,
                custom=True,
            )
        )
    return result


def add_custom(body: SentenceCreate) -> SentenceOut:
    lang = body.lang or config_loader.get_default_language()
    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Sentence text cannot be empty")

    valid = config_loader.get_difficulty_ids()
    difficulty = body.difficulty if body.difficulty in valid else _default_difficulty()
    custom = load_custom(lang)

    if any(s.get("text", "").strip().lower() == text.lower() for s in custom):
        raise HTTPException(status_code=409, detail="This sentence is already in your list")

    entry = {
        "id": f"custom-{uuid.uuid4().hex[:8]}",
        "text": text,
        "difficulty": difficulty,
        "translation": body.translation.strip() if body.translation else None,
    }
    custom.append(entry)
    _save_custom(lang, custom)

    logger.info("Added custom sentence | id=%s lang=%s", entry["id"], lang)

    return SentenceOut(
        id=entry["id"],
        text=entry["text"],
        difficulty=entry["difficulty"],
        translation=entry.get("translation"),
        lang=lang,
        custom=True,
    )


def delete_custom(lang: str, sentence_id: str) -> None:
    custom = load_custom(lang)
    filtered = [s for s in custom if s.get("id") != sentence_id]
    if len(filtered) == len(custom):
        raise HTTPException(status_code=404, detail="Custom sentence not found")
    _save_custom(lang, filtered)
    logger.info("Deleted custom sentence | id=%s lang=%s", sentence_id, lang)
