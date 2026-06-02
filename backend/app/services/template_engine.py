import re
from typing import Any


class _SafeDict(dict):
    def __missing__(self, key: str) -> str:
        return ""


def render_template(template: str, context: dict[str, Any], *, max_passes: int = 8) -> str:
    """Replace {key} placeholders from context; missing keys become empty.

    Runs multiple passes so nested templates work (e.g. rule message
    ``{labels.feedback.keep_going_message}`` expanding to text that still
    contains ``{difficult_sounds_count}``).
    """
    if not template:
        return ""

    def replacer(match: re.Match) -> str:
        key = match.group(1).strip()
        val = context.get(key, "")
        if val is None:
            return ""
        return str(val)

    resolved = template
    for _ in range(max_passes):
        next_pass = re.sub(r"\{([^}]+)\}", replacer, resolved)
        if next_pass == resolved:
            break
        resolved = next_pass
    return resolved


def resolve_value(value: Any, context: dict[str, Any]) -> Any:
    if isinstance(value, str):
        return render_template(value, context)
    if isinstance(value, dict):
        return {k: resolve_value(v, context) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve_value(v, context) for v in value]
    return value


def build_template_context(
    *,
    overall: int = 0,
    text_score: int = 0,
    pron_score: int = 0,
    audio_score: int = 0,
    expected: str = "",
    transcript: str = "",
    correct_count: int = 0,
    wrong_count: int = 0,
    difficult_sounds_count: int = 0,
    language_name: str = "",
    word_errors: list | None = None,
    thresholds: dict | None = None,
    labels: dict | None = None,
    sound: dict | None = None,
    phoneme_word: str = "",
    phoneme_hint: str = "",
) -> dict[str, Any]:
    word_errors = word_errors or []
    subs = [e for e in word_errors if getattr(e, "type", None) == "substitution" or (isinstance(e, dict) and e.get("type") == "substitution")]
    missing = [e for e in word_errors if getattr(e, "type", None) == "missing" or (isinstance(e, dict) and e.get("type") == "missing")]

    def _exp(e) -> str:
        return getattr(e, "expected", None) or (e.get("expected") if isinstance(e, dict) else "") or ""

    def _heard(e) -> str:
        return getattr(e, "heard", None) or (e.get("heard") if isinstance(e, dict) else "") or ""

    missing_list = ", ".join(f"«{_exp(e)}»" for e in missing[:5])
    first_sub = subs[0] if subs else None

    ctx: dict[str, Any] = {
        "overall": overall,
        "text_score": text_score,
        "pron_score": pron_score,
        "audio_score": audio_score,
        "expected": expected,
        "transcript": transcript,
        "correct_count": correct_count,
        "wrong_count": wrong_count,
        "difficult_sounds_count": difficult_sounds_count,
        "language_name": language_name,
        "missing_words_list": missing_list,
        "first_expected": _exp(first_sub) if first_sub else "",
        "first_heard": _heard(first_sub) if first_sub else "?",
        "phoneme_word": phoneme_word,
        "phoneme_hint": phoneme_hint,
    }

    if thresholds:
        for k, v in thresholds.items():
            ctx[f"threshold.{k}"] = v

    if labels:
        for section, items in labels.items():
            if isinstance(items, dict):
                for k, v in items.items():
                    ctx[f"labels.{section}.{k}"] = v

    if sound:
        ctx["sound_name"] = sound.get("name", "")
        ctx["sound_description"] = sound.get("description", "")
        ctx["sound_practice_tip"] = sound.get("tip", sound.get("practice_tip", ""))
        ctx["sound_example_word"] = sound.get("example_word", "…")

    return ctx
