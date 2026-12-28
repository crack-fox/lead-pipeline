WEIGHTS = {
    "no_site": 30,
    "low_psi": 10,
    "missing_viewport": 15,
    "missing_schema": 10,
    "builder": 5,
    "low_reviews": 10,
    "strong_reviews_weakness": 20,
}

PSI_WEAK_THRESHOLD = 50
PSI_STRONG_WEAKNESS_THRESHOLD = 60
STRONG_REVIEWS_COUNT = 50
STRONG_REVIEWS_RATING = 4.5
WEAK_BUILDERS = {"wix", "godaddy", "weebly"}


def _is_true(value) -> bool:
    return value is True or str(value).strip().lower() == "true"


def _is_false(value) -> bool:
    return value is False or str(value).strip().lower() == "false"


def _number(value):
    if value is None or str(value).strip() == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def score_row(row: dict) -> dict:
    """Return v2 scores and segment using only already-stored derived fields."""
    psi = _number(row.get("psi"))
    has_site_false = _is_false(row.get("has_site"))
    viewport_false = _is_false(row.get("viewport"))
    schema_false = _is_false(row.get("schema"))
    builder = str(row.get("builder") or "").strip().lower()
    low_reviews = str(row.get("low_reviews_flag") or "").strip() == "1"
    strong_reviews = str(row.get("strong_reviews_flag") or "").strip() == "1"

    weak_web_presence = (
        has_site_false
        or (psi is not None and psi < PSI_STRONG_WEAKNESS_THRESHOLD)
        or viewport_false
        or schema_false
        or builder in WEAK_BUILDERS
    )

    score_a = 0
    if has_site_false:
        score_a += WEIGHTS["no_site"]
    if psi is not None and psi < PSI_WEAK_THRESHOLD:
        score_a += WEIGHTS["low_psi"]
    if viewport_false:
        score_a += WEIGHTS["missing_viewport"]
    if schema_false:
        score_a += WEIGHTS["missing_schema"]
    if builder in WEAK_BUILDERS:
        score_a += WEIGHTS["builder"]
    if low_reviews:
        score_a += WEIGHTS["low_reviews"]

    score_b = 0
    if strong_reviews and weak_web_presence:
        score_b = WEIGHTS["strong_reviews_weakness"]
        if has_site_false:
            score_b += WEIGHTS["no_site"]
        if psi is not None and psi < PSI_WEAK_THRESHOLD:
            score_b += WEIGHTS["low_psi"]
        if viewport_false:
            score_b += WEIGHTS["missing_viewport"]
        if schema_false:
            score_b += WEIGHTS["missing_schema"]
        if builder in WEAK_BUILDERS:
            score_b += WEIGHTS["builder"]

    segment = "B" if strong_reviews and weak_web_presence else "A" if score_a else ""
    return {
        "score_v2_a": score_a,
        "score_v2_b": score_b,
        "segment": segment,
    }
