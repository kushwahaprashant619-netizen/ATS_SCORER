
import re
from rapidfuzz import fuzz


def normalize_skill(skill: str) -> str:
    """
    Normalize skill names for consistent comparison.
    """
    if not skill:
        return ""

    skill = str(skill).lower().strip()
    skill = re.sub(r'[^a-z0-9+#.]', ' ', skill)
    skill = re.sub(r'\s+', ' ', skill)

    return skill.strip()


def fuzzy_match_keywords(
    resume_keywords,
    jd_keywords,
    threshold=80
):
    """
    Compare resume keywords with job description keywords.
    """

    matched = []
    missing = []

    normalized_resume = [
        normalize_skill(keyword)
        for keyword in resume_keywords
        if normalize_skill(keyword)
    ]

    for keyword in jd_keywords:

        normalized_jd = normalize_skill(keyword)

        if not normalized_jd:
            continue

        best_score = max(
            (
                fuzz.token_sort_ratio(normalized_jd, resume_keyword)
                for resume_keyword in normalized_resume
            ),
            default=0
        )

        if best_score >= threshold:
            matched.append(keyword)
        else:
            missing.append(keyword)

    return {
        "matched": matched,
        "missing": missing
    }
