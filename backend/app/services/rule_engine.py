from typing import Any


def _compare(actual: Any, op: str, expected: Any) -> bool:
    try:
        if op == "gte":
            return float(actual) >= float(expected)
        if op == "gt":
            return float(actual) > float(expected)
        if op == "lt":
            return float(actual) < float(expected)
        if op == "lte":
            return float(actual) <= float(expected)
        if op == "eq":
            return actual == expected
    except (TypeError, ValueError):
        return False
    return False


def evaluate_condition(condition: dict[str, Any], ctx: dict[str, Any]) -> bool:
    """Evaluate declarative conditions against a flat context."""
    for key, expected in condition.items():
        if key == "default":
            continue

        if key == "has_substitution":
            if bool(ctx.get("has_substitution")) != bool(expected):
                return False
            continue
        if key == "has_missing":
            if bool(ctx.get("has_missing")) != bool(expected):
                return False
            continue
        if key == "has_phoneme_issue":
            if bool(ctx.get("has_phoneme_issue")) != bool(expected):
                return False
            continue
        if key == "has_struggled_sound":
            if bool(ctx.get("has_struggled_sound")) != bool(expected):
                return False
            continue
        if key == "has_unstruggled_hard_sound":
            if bool(ctx.get("has_unstruggled_hard_sound")) != bool(expected):
                return False
            continue
        if key == "transcript_too_short":
            if bool(ctx.get("transcript_too_short")) != bool(expected):
                return False
            continue

        if key.endswith("_gte"):
            field = key[:-4]
            if not _compare(ctx.get(field, 0), "gte", expected):
                return False
        elif key.endswith("_gt"):
            field = key[:-3]
            if not _compare(ctx.get(field, 0), "gt", expected):
                return False
        elif key.endswith("_lte"):
            field = key[:-4]
            if not _compare(ctx.get(field, 0), "lte", expected):
                return False
        elif key.endswith("_lt"):
            field = key[:-3]
            if not _compare(ctx.get(field, 0), "lt", expected):
                return False
        else:
            if ctx.get(key) != expected:
                return False

    return True
