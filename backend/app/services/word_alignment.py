import re
from difflib import SequenceMatcher

from app.models.schemas import WordAlignmentToken


def _norm(word: str) -> str:
    return re.sub(r"[^\wäöüß]", "", word.lower(), flags=re.UNICODE)


def _split_words(text: str) -> list[str]:
    return re.findall(r"\S+", text.strip()) or []


def build_word_alignment(expected: str, heard: str) -> list[WordAlignmentToken]:
    """Align expected vs spoken text for per-word highlighting."""
    exp_words = _split_words(expected)
    heard_words = _split_words(heard)
    exp_norm = [_norm(w) for w in exp_words]
    heard_norm = [_norm(w) for w in heard_words]

    tokens: list[WordAlignmentToken] = []
    matcher = SequenceMatcher(None, exp_norm, heard_norm)

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for k, i in enumerate(range(i1, i2)):
                j = j1 + k
                tokens.append(
                    WordAlignmentToken(
                        word=exp_words[i],
                        heard_word=heard_words[j] if j < len(heard_words) else None,
                        status="correct",
                    )
                )
        elif tag == "replace":
            exp_len = i2 - i1
            heard_len = j2 - j1
            for k in range(max(exp_len, heard_len)):
                if k < exp_len and k < heard_len:
                    tokens.append(
                        WordAlignmentToken(
                            word=exp_words[i1 + k],
                            heard_word=heard_words[j1 + k],
                            status="wrong",
                        )
                    )
                elif k < exp_len:
                    tokens.append(
                        WordAlignmentToken(
                            word=exp_words[i1 + k],
                            heard_word=None,
                            status="missing",
                        )
                    )
                else:
                    tokens.append(
                        WordAlignmentToken(
                            word="",
                            heard_word=heard_words[j1 + k],
                            status="extra",
                        )
                    )
        elif tag == "delete":
            for i in range(i1, i2):
                tokens.append(
                    WordAlignmentToken(
                        word=exp_words[i],
                        heard_word=None,
                        status="missing",
                    )
                )
        elif tag == "insert":
            for j in range(j1, j2):
                tokens.append(
                    WordAlignmentToken(
                        word="",
                        heard_word=heard_words[j],
                        status="extra",
                    )
                )

    return tokens
