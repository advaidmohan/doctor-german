import re

from app.models.schemas import DifficultSound
from app.services import config_loader


def _find_in_text(text: str, pattern: str) -> bool:
    return bool(re.search(pattern, text, re.IGNORECASE | re.UNICODE))


def _word_has_sound(word: str, sound: dict) -> bool:
    w = word.lower()
    return any(re.search(p, w, re.IGNORECASE | re.UNICODE) for p in sound.get("patterns", []))


def _norm_word(word: str) -> str:
    return re.sub(r"[^\wäöüß]", "", word.lower(), flags=re.UNICODE)


def _phoneme_hint_from_config(word: str, expected: str, heard: str, lang: str) -> str:
    try:
        cfg = config_loader.get_sounds_config(lang)
    except Exception:
        return f"Focus on the vowels and consonants in '{word}'."

    for rule in cfg.get("phoneme_hints", []):
        cond = rule.get("condition", {})
        if cond.get("default"):
            return rule.get("template", "").format(word=word)
        if cond.get("expected_contains") and cond["expected_contains"] not in expected:
            continue
        if cond.get("heard_lacks") and cond["heard_lacks"] in heard:
            continue
        return rule.get("template", "").format(word=word)

    return f"Focus on the vowels and consonants in '{word}'."


def detect_difficult_sounds(
    expected_text: str,
    struggled_words: set[str],
    lang: str | None = None,
) -> list[DifficultSound]:
    lang = lang or config_loader.get_default_language()
    cfg = config_loader.get_sounds_config(lang)
    patterns = cfg.get("sounds", [])
    difficulty_order = {
        d: i for i, d in enumerate(cfg.get("difficulty_order", []))
    }

    text_lower = expected_text.lower()
    results: list[DifficultSound] = []

    for sound in patterns:
        present = any(_find_in_text(text_lower, p) for p in sound.get("patterns", []))
        if not present:
            continue

        example_word: str | None = None
        struggled = False
        for word in re.findall(r"\S+", expected_text):
            if _word_has_sound(word, sound):
                example_word = re.sub(r"[^\wäöüß]", "", word, flags=re.IGNORECASE)
                if _norm_word(word) in struggled_words:
                    struggled = True
                break

        results.append(
            DifficultSound(
                sound_id=sound["id"],
                name=sound["name"],
                description=sound["description"],
                difficulty=sound["difficulty"],
                present_in_sentence=True,
                struggled=struggled,
                example_word=example_word,
                practice_tip=sound["tip"],
            )
        )

    results.sort(
        key=lambda s: (
            not s.struggled,
            difficulty_order.get(s.difficulty, 99),
        )
    )
    return results


def phoneme_hint(word: str, expected: str, heard: str, lang: str | None = None) -> str:
    lang = lang or config_loader.get_default_language()
    return _phoneme_hint_from_config(word, expected, heard, lang)
