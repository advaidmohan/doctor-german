import re
from difflib import SequenceMatcher

import jiwer
import librosa
import numpy as np
from numpy.typing import NDArray

from app.models.schemas import AnalyzeResponse, PhonemeIssue, WordError
from app.services import config_loader
from app.services.feedback_engine import generate_smart_feedback, generate_tips_from_rules
from app.services.german_sounds import detect_difficult_sounds, phoneme_hint
from app.services.word_alignment import build_word_alignment

_PHONEMIZER = None
_PHONEMIZER_AVAILABLE = None


def _get_phonemizer():
    global _PHONEMIZER, _PHONEMIZER_AVAILABLE
    if _PHONEMIZER_AVAILABLE is False:
        return None
    if _PHONEMIZER is None:
        try:
            from phonemizer import phonemize
            from phonemizer.backend import EspeakBackend

            _PHONEMIZER = lambda text, lang: phonemize(
                text,
                language=lang,
                backend=EspeakBackend(),
                strip=True,
                preserve_punctuation=False,
                with_stress=True,
            )
            _PHONEMIZER_AVAILABLE = True
        except Exception:
            _PHONEMIZER_AVAILABLE = False
            return None
    return _PHONEMIZER


def _normalize(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\säöüß]", "", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text)


def _word_list(text: str) -> list[str]:
    return [w for w in _normalize(text).split() if w]


def _phonemizer_lang(lang: str) -> str:
    info = config_loader.get_language(lang)
    return (info or {}).get("phonemizer_code", lang)


def text_accuracy_score(expected: str, heard: str) -> tuple[int, list[WordError]]:
    exp_words = _word_list(expected)
    heard_words = _word_list(heard)
    limits = config_loader.get_limits()
    max_errors = int(limits.get("max_word_errors", 8))

    if not exp_words:
        return 0, []

    if not heard_words:
        return 0, [
            WordError(expected=w, heard="", type="missing")
            for w in exp_words[:max_errors]
        ]

    wer = float(jiwer.wer(" ".join(exp_words), " ".join(heard_words)))
    score = max(0, min(100, int(round(100 * (1 - wer)))))

    errors: list[WordError] = []
    matcher = SequenceMatcher(None, exp_words, heard_words)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        if tag == "replace":
            for ei, hj in zip(range(i1, i2), range(j1, j2), strict=False):
                errors.append(
                    WordError(
                        expected=exp_words[ei],
                        heard=heard_words[hj] if hj < len(heard_words) else "",
                        type="substitution",
                    )
                )
        elif tag == "delete":
            for ei in range(i1, i2):
                errors.append(
                    WordError(expected=exp_words[ei], heard="", type="missing")
                )
        elif tag == "insert":
            for hj in range(j1, j2):
                errors.append(
                    WordError(expected="", heard=heard_words[hj], type="extra")
                )

    return score, errors[:max_errors]


def phoneme_accuracy_score(
    expected: str, heard: str, lang: str
) -> tuple[int, list[PhonemeIssue]]:
    phonemize_fn = _get_phonemizer()
    if phonemize_fn is None:
        return 70, []

    ph_lang = _phonemizer_lang(lang)
    exp_words = _word_list(expected)
    heard_words = _word_list(heard)
    if not exp_words or not heard_words:
        return 0, []

    thresholds = config_loader.get_thresholds()
    phoneme_threshold = float(thresholds.get("phoneme_distance", 0.15))
    max_issues = int(config_loader.get_limits().get("max_phoneme_issues", 6))

    issues: list[PhonemeIssue] = []
    total_distance = 0
    comparisons = 0

    matcher = SequenceMatcher(None, exp_words, heard_words)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag not in ("equal", "replace"):
            continue
        for ei, hj in zip(range(i1, i2), range(j1, j2), strict=False):
            ew, hw = exp_words[ei], heard_words[hj]
            try:
                ep = phonemize_fn(ew, ph_lang)
                hp = phonemize_fn(hw, ph_lang)
            except Exception:
                continue
            comparisons += 1
            dist = float(jiwer.wer(ep, hp))
            total_distance += dist
            if dist > phoneme_threshold:
                hint = phoneme_hint(ew, ep, hp, lang)
                issues.append(
                    PhonemeIssue(
                        word=ew,
                        expected_phonemes=ep,
                        heard_phonemes=hp,
                        hint=hint,
                    )
                )

    if comparisons == 0:
        return 70, issues

    avg_dist = total_distance / comparisons
    score = max(0, min(100, int(round(100 * (1 - avg_dist)))))
    return score, issues[:max_issues]


def _mfcc_features(path: str, n_mfcc: int = 13) -> NDArray[np.float64]:
    y, sr = librosa.load(path, sr=16000, mono=True)
    if len(y) < 1600:
        return np.zeros((n_mfcc, 1))
    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=n_mfcc)
    return mfcc / (np.linalg.norm(mfcc) + 1e-8)


def _dtw_distance(a: NDArray[np.float64], b: NDArray[np.float64]) -> float:
    n, m = a.shape[1], b.shape[1]
    dtw = np.full((n + 1, m + 1), np.inf)
    dtw[0, 0] = 0.0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost = np.linalg.norm(a[:, i - 1] - b[:, j - 1])
            dtw[i, j] = cost + min(dtw[i - 1, j], dtw[i, j - 1], dtw[i - 1, j - 1])
    return float(dtw[n, m])


def audio_similarity_score(reference_path: str, user_path: str) -> int:
    try:
        ref_mfcc = _mfcc_features(reference_path)
        user_mfcc = _mfcc_features(user_path)
        dist = _dtw_distance(ref_mfcc, user_mfcc)
        similarity = max(0, min(100, int(round(100 * np.exp(-dist / 50)))))
        return similarity
    except Exception:
        return 50


def analyze_recording(
    expected_text: str,
    user_audio_path: str,
    reference_audio_path: str,
    transcript: str,
    lang: str | None = None,
    ref_url: str = "",
    user_url: str = "",
) -> AnalyzeResponse:
    lang = lang or config_loader.get_default_language()
    heard = transcript
    thresholds = config_loader.get_thresholds()
    min_words = int(thresholds.get("min_words_in_transcript", 2))

    if not _normalize(heard) or len(_word_list(heard)) < min_words:
        msg = config_loader.get_app_config().get("labels", {}).get("errors", {}).get(
            "transcript_too_short",
            "Could not hear enough speech. Please record again clearly.",
        )
        raise ValueError(msg)

    text_score, word_errors = text_accuracy_score(expected_text, heard)
    pron_score, phoneme_issues = phoneme_accuracy_score(expected_text, heard, lang)
    audio_score = audio_similarity_score(reference_audio_path, user_audio_path)

    weights = config_loader.get_weights()
    overall = int(
        round(
            weights.get("text", 0.45) * text_score
            + weights.get("pronunciation", 0.35) * pron_score
            + weights.get("audio", 0.2) * audio_score
        )
    )
    overall = max(0, min(100, overall))

    alignment = build_word_alignment(expected_text, heard)

    struggled_words = {
        t.word.lower()
        for t in alignment
        if t.status in ("wrong", "missing") and t.word
    }
    struggled_words |= {e.expected.lower() for e in word_errors if e.expected}

    difficult_sounds = detect_difficult_sounds(expected_text, struggled_words, lang)

    smart_feedback = generate_smart_feedback(
        overall=overall,
        text_score=text_score,
        pron_score=pron_score,
        audio_score=audio_score,
        expected=expected_text,
        transcript=heard,
        word_errors=word_errors,
        alignment=alignment,
        phoneme_issues=phoneme_issues,
        difficult_sounds=difficult_sounds,
        lang=lang,
    )

    tips = generate_tips_from_rules(
        text_score,
        pron_score,
        audio_score,
        heard,
        word_errors,
        phoneme_issues,
        alignment,
        difficult_sounds,
        lang,
    )
    for fb in smart_feedback[:3]:
        if fb.message not in tips:
            tips.append(fb.message)
    tips = list(dict.fromkeys(tips))

    return AnalyzeResponse(
        overall_accuracy=overall,
        text_accuracy=text_score,
        pronunciation_score=pron_score,
        audio_similarity=audio_score,
        transcript=heard,
        expected=expected_text,
        word_errors=word_errors,
        phoneme_issues=phoneme_issues,
        word_alignment=alignment,
        difficult_sounds=difficult_sounds,
        smart_feedback=smart_feedback,
        tips=tips,
        reference_audio_url=ref_url,
        user_audio_url=user_url,
    )
