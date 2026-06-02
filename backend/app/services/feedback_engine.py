from app.models.schemas import (
    DifficultSound,
    FeedbackItem,
    PhonemeIssue,
    WordAlignmentToken,
    WordError,
)
from app.services import config_loader
from app.services.rule_engine import evaluate_condition
from app.services.template_engine import build_template_context, render_template, resolve_value


def _eval_context(
    overall: int,
    text_score: int,
    pron_score: int,
    audio_score: int,
    expected: str,
    transcript: str,
    word_errors: list[WordError],
    alignment: list[WordAlignmentToken],
    phoneme_issues: list[PhonemeIssue],
    difficult_sounds: list[DifficultSound],
    lang: str,
) -> dict:
    thresholds = config_loader.get_thresholds()
    labels = config_loader.get_app_config().get("labels", {})
    lang_info = config_loader.get_language(lang) or {}
    subs = [e for e in word_errors if e.type == "substitution"]
    missing = [e for e in word_errors if e.type == "missing"]
    struggled = [s for s in difficult_sounds if s.struggled]
    min_words = int(thresholds.get("min_words_in_transcript", 2))
    word_count = len([w for w in transcript.split() if w.strip()])

    base = build_template_context(
        overall=overall,
        text_score=text_score,
        pron_score=pron_score,
        audio_score=audio_score,
        expected=expected,
        transcript=transcript,
        correct_count=sum(1 for t in alignment if t.status == "correct"),
        wrong_count=sum(1 for t in alignment if t.status in ("wrong", "missing")),
        difficult_sounds_count=len(difficult_sounds),
        language_name=lang_info.get("name", lang),
        word_errors=word_errors,
        thresholds=thresholds,
        labels=labels,
    )
    base.update(
        {
            "has_substitution": len(subs) > 0,
            "has_missing": len(missing) > 0,
            "has_phoneme_issue": len(phoneme_issues) > 0,
            "has_struggled_sound": len(struggled) > 0,
            "has_unstruggled_hard_sound": any(
                s.difficulty == "hard" and not s.struggled for s in difficult_sounds
            ),
            "transcript_too_short": word_count < min_words,
        }
    )
    return base


def generate_smart_feedback(
    overall: int,
    text_score: int,
    pron_score: int,
    audio_score: int,
    expected: str,
    transcript: str,
    word_errors: list[WordError],
    alignment: list[WordAlignmentToken],
    phoneme_issues: list[PhonemeIssue],
    difficult_sounds: list[DifficultSound],
    lang: str | None = None,
) -> list[FeedbackItem]:
    lang = lang or config_loader.get_default_language()
    cfg = config_loader.get_app_config()
    rules = cfg.get("feedback_rules", [])
    limits = config_loader.get_limits()
    max_items = int(limits.get("max_feedback_items", 6))
    max_struggled = int(limits.get("max_struggled_sounds_in_feedback", 2))

    ctx = _eval_context(
        overall,
        text_score,
        pron_score,
        audio_score,
        expected,
        transcript,
        word_errors,
        alignment,
        phoneme_issues,
        difficult_sounds,
        lang,
    )

    items: list[FeedbackItem] = []
    seen_titles: set[str] = set()

    for rule in sorted(rules, key=lambda r: r.get("priority", 99)):
        condition = resolve_value(rule.get("condition", {}), ctx)
        if not evaluate_condition(condition, ctx):
            continue

        repeat_per = rule.get("repeat_per")
        repeat_items: list[dict] = [{}]

        if repeat_per == "struggled_sound":
            struggled = [s for s in difficult_sounds if s.struggled][:max_struggled]
            repeat_items = [
                {
                    "sound_name": s.name,
                    "sound_description": s.description,
                    "sound_practice_tip": s.practice_tip,
                    "sound_example_word": s.example_word or "…",
                }
                for s in struggled
            ] or []
        elif repeat_per == "phoneme_issue":
            repeat_items = [
                {"phoneme_word": p.word, "phoneme_hint": p.hint}
                for p in phoneme_issues[:2]
            ] or []
        elif repeat_per == "unstruggled_hard_sound":
            hard = next(
                (s for s in difficult_sounds if s.difficulty == "hard" and not s.struggled),
                None,
            )
            repeat_items = (
                [
                    {
                        "sound_name": hard.name,
                        "sound_description": hard.description,
                        "sound_practice_tip": hard.practice_tip,
                    }
                ]
                if hard
                else []
            )

        if not repeat_items:
            repeat_items = [{}]

        for extra in repeat_items:
            item_ctx = {**ctx, **extra}
            title = render_template(rule.get("title", ""), item_ctx)
            message = render_template(rule.get("message", ""), item_ctx)
            if not title or not message or title in seen_titles:
                continue
            seen_titles.add(title)
            items.append(
                FeedbackItem(
                    category=rule.get("category", "encouragement"),
                    title=title,
                    message=message,
                    priority=int(rule.get("priority", 5)),
                )
            )
            if len(items) >= max_items:
                return items

    return items[:max_items]


def generate_tips_from_rules(
    text_score: int,
    pron_score: int,
    audio_score: int,
    transcript: str,
    word_errors: list[WordError],
    phoneme_issues: list[PhonemeIssue],
    alignment: list[WordAlignmentToken],
    difficult_sounds: list[DifficultSound],
    lang: str | None = None,
) -> list[str]:
    lang = lang or config_loader.get_default_language()
    cfg = config_loader.get_app_config()
    tip_rules = cfg.get("tip_rules", [])
    limits = config_loader.get_limits()
    max_tips = int(limits.get("max_tips", 8))

    ctx = _eval_context(
        0,
        text_score,
        pron_score,
        audio_score,
        "",
        transcript,
        word_errors,
        alignment,
        phoneme_issues,
        difficult_sounds,
        lang,
    )

    tips: list[str] = []
    for rule in tip_rules:
        condition = resolve_value(rule.get("condition", {}), ctx)
        if not evaluate_condition(condition, ctx):
            continue

        if rule.get("id") == "phoneme" and phoneme_issues:
            for issue in phoneme_issues[:2]:
                msg = render_template(
                    rule.get("message", "{phoneme_hint}"),
                    {**ctx, "phoneme_hint": issue.hint},
                )
                if msg and msg not in tips:
                    tips.append(msg)
            continue

        msg = render_template(rule.get("message", ""), ctx)
        if msg and msg not in tips:
            tips.append(msg)

    return tips[:max_tips]
